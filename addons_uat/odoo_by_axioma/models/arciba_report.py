from odoo import api, fields, models, tools, _
import base64
import re
from datetime import datetime
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class AfipArcibaReport(models.Model):
    _name = "afip.arciba.report"
    _auto = False

    id = fields.Char(string='Id interno')
    importe = fields.Float(string='Importe')
    partner = fields.Many2one('res.partner',string='Partner')
    operacion = fields.Integer('Operacion')
    fecha = fields.Datetime('Fecha')    
    move_id = fields.Integer(string='move id')
    #move_type = fields.Char(string='move_type')
    tipo_operacion = fields.Char(string='Tipo de operacion')
    move_name = fields.Char(string='Nombre apunte contable')
    
    @api.model
    def init(self):
        """ Reporte ARCIBA """
        tools.drop_view_if_exists(self._cr, 'afip_arciba_report')
        self._cr.execute(""" CREATE VIEW afip_arciba_report AS (
            SELECT
                1 AS operacion,
                'Retencion' AS tipo_operacion,
                aml.amount_currency AS importe,
                aml.id AS id,
                aml.move_id AS move_id,
                am.partner_id AS partner,
                (aml.date + interval '3 hour') AS fecha,
                aml.move_name AS move_name
            FROM account_move_line AS aml
            INNER JOIN account_move AS am ON am.id = aml.move_id
            INNER JOIN account_journal AS aj ON aj.id = am.journal_id
            WHERE aml.amount_currency != 0
                AND aml.account_id = 824
                AND aj.type IN ('bank', 'cash')
                AND am.state = 'posted'
                AND am.partner_id IS NOT NULL
                AND am.create_date IS NOT NULL

            UNION

            
            SELECT 
                2 as operacion,            
                'Percepcion' as tipo_operacion,
                aml.amount_currency as importe,
                aml.id as id,
                aml.move_id as move_id,
                am.partner_id as partner,
                am.create_date as fecha,
                aml.move_name as move_name
            FROM account_move_line as aml
            INNER JOIN account_move am on am.id = aml.move_id
            WHERE aml.amount_currency != 0


                AND am.state = 'posted'
                AND aml.account_id = 635
                AND am.partner_id is not null
                AND am.create_date is not null
                AND LOWER(aml.name) like '%iibb caba realizada%'

            

        )""") 

                
    def descarga_reporte_rp(self):
        output = ""
        codigo_de_norma = "029"
        id_grupos_impuesto_iva = [86,99,76,49,68,60,55,92]
        
        type_document_partner = {
            "CUIT" : 3,
            "CUIL" : 2,
            "CDI" : 1
        }
        
        type_comprobante = {
            "FACTURA" : 1,
            "NOTA DE DEBITO" : 2,
            "ORDEN DE PAGO" : 3,
            "BOLETA DE DEPOSITO" : 4,
            "LIQUIDACION" : 5,
            "CERT DE OBRA" : 6,
            "RECIBO" : 7,
            "CONT DE LOC DE SERV?": 8,
            "OTRO COMPROBANTE?": 9,
            "FACTURA DE CREDITO ELECTRONICA" : 10,
            "NOTA DE DEBITO ELECTRONICA" : 11,
            "ORDEN DE PAGO COMPR" : 12,
            "OTRO COMPROBANTE?" :13
        }
                
        for line in self:
            #raise ValidationError(_("Se procesaron {} registros.\n Registros con error: {}".format(cantidadOK,detalleErrores)))
            
            #pagoactual = self.env["account.payment"].search([("id","=",line.id)],limit = 1)
            current_move_line = self.env["account.move.line"].search([("id","=",line.id)],limit = 1)
            current_move = current_move_line.move_id
            
            if line.operacion == 1:
                #Proceso RETENCION
                comprobante = False
                tiene_factura = False

                importe_retencion = current_move_line.amount_currency * -1 #evaluar usar campo credit
                
                _logger.error(importe_retencion)
                #Obtengo todas las lineas conciliadas del asiento al que pertenece el apunte actual
                apuntes_relacionados = []
                for move_line in current_move.line_ids:
                    apuntes_relacionados += move_line._all_reconciled_lines().filtered(lambda l: l.matched_debit_ids or l.matched_credit_ids)

                #Deberia haber recuperado 2 apuntes de 2 asientos distintos. 
                #Ignoro el del asiento actual, que esta vinculado al pago de la retencion.
                #Me quedo con el otro asiento, que esta vinculado a la factura

                asiento_hermano = False
                for apunte in apuntes_relacionados:
                    if apunte.move_id.id != current_move_line.move_id.id:
                        asiento_hermano = apunte.move_id

                if not asiento_hermano:
                    continue

                #Ahora que tengo el asiento "hermano" que esta relacionado a la factura, voy a buscar la factura.
                apuntes_relacionados = []
                for move_line in asiento_hermano.line_ids:
                    apuntes_relacionados += move_line._all_reconciled_lines().filtered(lambda l: (l.matched_debit_ids or l.matched_credit_ids) and l.move_id.move_type == 'in_invoice')

                if not apuntes_relacionados:
                    continue

                # agarro todas las facturas relacionadas al asiento hermano
                facturas_relacionadas = list(set([apunte.move_id for apunte in apuntes_relacionados]))
                
                base_imponible = 0
                monto_iva = 0
                monto_total = 0
                importe_iva = 0
                calculo_importe_otros_conceptos = 0
                
                for factura in facturas_relacionadas:
                    base_imponible += factura.amount_untaxed
                    monto_iva += factura.amount_tax
                    monto_total += factura.amount_total
                
                amount_tax = monto_iva
                calculo_importe_otros_conceptos = amount_tax - monto_iva
                
                                
                
                alicuota_retencion = (importe_retencion/base_imponible)*100
                alicuota_retencion = round(alicuota_retencion, 2)
                
                
                #raise ValidationError(_("Se procesaron: {}".format(alicuota_retencion)))
                
                retenido = current_move_line.partner_id
                responsabilidadAfip = retenido.l10n_ar_afip_responsibility_type_id
                
                if responsabilidadAfip.code == '4':
                    situacion_afip_retenido = '3'
                elif responsabilidadAfip.code == '6':
                    situacion_afip_retenido = '4'
                else:
                    situacion_afip_retenido = responsabilidadAfip.code
                
                #importe_iva = 0.00 #Isoterma envia el IVA en 0 por algun motivo
                importe_iva = monto_iva
                
                tiene_factura = False

                factura_relacionada = facturas_relacionadas[0] if facturas_relacionadas else False
                if factura_relacionada:
                    tiene_factura = True
                    comprobante = factura_relacionada
                    document_type = self.env["l10n_latam.document.type"].search([("id","=",comprobante.l10n_latam_document_type_id.id)], limit = 1)
                    letraComprobante = " " if not comprobante.l10n_latam_document_type_id.l10n_ar_letter else comprobante.l10n_latam_document_type_id.l10n_ar_letter
                    numeroComprobante = int(''.join(filter(str.isdigit, str(comprobante.name))))
                else:
                    numeroComprobante = current_move_line.id
                    letraComprobante = " "
                
                monto_formateado = "{:.2f}".format(monto_total).replace(".", ",")
                # Obtener el pago asociado al asiento actual (retención)
                pago_actual = False
                for linea in current_move.line_ids:
                    reconciled_lines = linea._all_reconciled_lines()
                    pagos = self.env["account.payment"].search([
                        ("move_id", "in", reconciled_lines.mapped("move_id").ids),
                        ("payment_ret_type", "=", "ret_iibb")
                    ])
                    if pagos:
                        pago_actual = pagos[0]
                        break

                _logger.error(f"pago_actual.alicuota_ret_iibb_aplicada{pago_actual.alicuota_ret_iibb_aplicada}")
                _logger.error(f"pago_actual.name: {pago_actual.name}")
                if pago_actual and pago_actual.alicuota_ret_iibb_aplicada:
                    alicuota_ret = pago_actual.alicuota_ret_iibb_aplicada

                else:
                    alicuota_ret = current_move.partner_id.sale_tax_retention.amount or 0.00
                    
                _logger.error(f"alicuita {alicuota_ret}")
                
                retention_suj_formateada = "{:.2f}".format(base_imponible).replace(".", ",")
                retention_formateada =  "{:.2f}".format(importe_retencion).replace(".", ",")     
                _logger.error(retention_formateada)
                #alicuota_formateada = "{:.2f}".format(alicuota_retencion).replace(".", ",")
                alicuota_formateada = "{:.2f}".format(alicuota_ret).replace(".", ",")
                
                num_sitib = retenido.l10n_ar_gross_income_type or " "
                type_doc_partner  = type_document_partner.get(retenido.l10n_latam_identification_type_id.name, " ")
                nro_certificado = current_move_line.id
                num_iibb = ""
                #_logger.error(retention_suj_formateada)
                
                importe_iva_formateado = "{:.2f}".format(importe_iva).replace(".", ",")
                importe_otros_conceptos = "{:.2f}".format(calculo_importe_otros_conceptos).replace(".", ",")

                #1 Tipo de operacion (1 = Retencion, 2 = Percepcion)
                output += str(line.operacion)#1
                #2 Codigo de norma, fijo en "029"
                output += codigo_de_norma #2
                #3 Fecha contable de la retención/percepción
                output += str(line.fecha.strftime('%d/%m/%Y')).replace("-","/")
                #4 Tipo de comprobante de origen de la retencion (factura = 01,  Orden de pago = 03...)
                if tiene_factura:
                    output += str(type_comprobante.get(str(document_type.report_name),"1")).zfill(2)  
                else:
                    output += str(type_comprobante.get('ORDEN DE PAGO',"03")).zfill(2)

                #5 Letra del comprobante de la retención    
                output += str(letraComprobante)         
                #6 Numero del comprobante de la retención (nro de la factura)
                output += str(numeroComprobante).zfill(16)
                #7 Fecha del comprobante
                #if tiene_factura:
                    #output += str(comprobante.create_date.strftime('%d/%m/%Y')).replace("-","/")
                #else:
                    #output += str(line.fecha.strftime('%d/%m/%Y')).replace("-","/")
                output += str(line.fecha.strftime('%d/%m/%Y')).replace("-","/")
                #8 Monto total del comprobante
                output += str(monto_formateado).zfill(16)
                #9 Nro certificado interno
                nro_certificado = str(nro_certificado).ljust(16) if not nro_certificado else str(nro_certificado).zfill(16)
                output += str(nro_certificado).zfill(16)                
                #10 Tipo de documento del retenido
                output += str(type_document_partner.get(retenido.l10n_latam_identification_type_id.name, " "))
                #11 Nro documento del retenido
                output += str("").ljust(11) if not retenido.vat else str(retenido.vat).replace("-","").ljust(11)
                
                if type_doc_partner == 3:                                              
                    if num_sitib == "local":
                        num_sitib = 1    
                        num_iibb = str("").zfill(11) if not retenido.l10n_ar_gross_income_number else retenido.l10n_ar_gross_income_number.replace("-", "").zfill(11)
                    elif num_sitib == "multilateral":
                        num_sitib = 2
                        num_iibb = str(retenido.vat).replace("-", "").zfill(11)                    
                    else:
                        num_sitib = 4
                        num_iibb = str("").zfill(11)                        
                else:                    
                    num_sitib = 4
                    num_iibb = str("").zfill(11) 
                #12 Situacion IIBB retenido
                output += str(num_sitib)
                #13 Nro IIBB Retenido
                output += num_iibb
                #14 Situacion IVA Retenido
                output += " " if not situacion_afip_retenido else situacion_afip_retenido
                #15 Razon Social del retenido
                output += (retenido.name[:30] if retenido.name else "").ljust(30)
                #16 Importe Otros conceptos
                output += importe_otros_conceptos.zfill(16)
                #17 Importe IVA
                output += str(importe_iva_formateado).zfill(16)
                #18 Monto sujeto a retencion (base imponible)
                output += str(retention_suj_formateada).zfill(16)
                #19 Alicuota de retencion
                output += str(alicuota_formateada).zfill(5)
                #20 Monto de retencion
                output += str(retention_formateada).zfill(16)
                #21 Monto de retencion de nuevo
                output += str(retention_formateada).zfill(16)
                #output += str(pagoactual.amount)
                output += "\n" 
            else:
                #PROCESO PERCEPCION
                #La percepción aplicada es un apunte contable de un impuesto en una linea de una factura
                #Obtengo la factura donde se aplicó la percepción
                
                importe_percepcion = current_move_line.amount_currency * -1
                internaltype = str(current_move.l10n_latam_document_type_id.internal_type)
                
                if not internaltype == 'invoice':
                    continue

                #Recupero la factura
                factura_relacionada = current_move

                #Ya teniendo la factura, obtengo los apuntes para distinguir IVA, Base imponible, etc
                apuntes_factura = factura_relacionada.line_ids

                monto_iva = 0
                base_imponible = 0
                monto_total = 0
                
                base_imponible = [x for x in list(apuntes_factura) if x.tax_base_amount > 0][0].tax_base_amount 
                lineas_iva = [x for x in list(apuntes_factura) if x.tax_group_id.id in id_grupos_impuesto_iva]
                if lineas_iva:
                    monto_iva = lineas_iva[0].amount_currency * -1
                    
                monto_total = [x for x in list(apuntes_factura) if x.debit > 0][0].debit

                alicuota_percepcion = (importe_percepcion/base_imponible)*100
                alicuota_percepcion = round(alicuota_percepcion, 2)

                #raise ValidationError(_("alicuota_retencion: {}".format(alicuota_retencion)))
                
                #pagos_asociados = self.env["account.move.line"].search([("move_id","=",line.move_id)])
                importe_iva = monto_iva

                tiene_factura = True
                document_type = self.env["l10n_latam.document.type"].search([("id","=",current_move.l10n_latam_document_type_id.id)], limit = 1)
                comprobante = current_move
                letraComprobante = " " if not comprobante.l10n_latam_document_type_id.l10n_ar_letter else comprobante.l10n_latam_document_type_id.l10n_ar_letter
                numeroComprobante = int(''.join(filter(str.isdigit, str(comprobante.name))))
                
                #raise ValidationError(_("alicuota_retencion: {}".format(numeroComprobante)))

                retenido = current_move.partner_id
                
                responsabilidadAfip = retenido.l10n_ar_afip_responsibility_type_id
                
                if responsabilidadAfip.code == '4':
                    situacion_afip_retenido = '3'
                elif responsabilidadAfip.code == '6':
                    situacion_afip_retenido = '4'
                else:
                    situacion_afip_retenido = responsabilidadAfip.code                
                
                alicuota_formateada = "{:.2f}".format(float(alicuota_percepcion)).replace(".", ",")
                
                #raise ValidationError(_("alicuota_retencion: {}".format(numeroComprobante)))

                num_sitib = retenido.l10n_ar_gross_income_type or " "
                importe_iva_formateado = "{:.2f}".format(importe_iva).replace(".", ",")
                monto_formateado = "{:.2f}".format(round(monto_total,2)).replace(".", ",")
                
                retention_suj_formateada = "{:.2f}".format(base_imponible).replace(".", ",")
                retention_formateada =  "{:.2f}".format(importe_percepcion).replace(".", ",")                
                alicuota_formateada = "{:.2f}".format(alicuota_percepcion).replace(".", ",")
                letraComprobante = " " if not comprobante.l10n_latam_document_type_id.l10n_ar_letter else comprobante.l10n_latam_document_type_id.l10n_ar_letter
                type_doc_partner  = type_document_partner.get(retenido.l10n_latam_identification_type_id.name, " ")
                num_iibb = ""
                nro_certificado = ""
                numeros = re.findall(r'\d+', str(comprobante.name))
                numeroComprobante = numeros[0]+ numeros[1]
                importe_otros_conceptos = "{:.2f}".format(0).replace(".", ",")                                
                
                #1 Tipo de operacion (1 = Retencion, 2 = Percepcion)
                output += str(line.operacion)
                #2 Codigo de norma, fijo en "029"
                output += codigo_de_norma #2
                #3 Fecha contable de la retención/percepción
                output += str(line.fecha.strftime('%d/%m/%Y')).replace("-","/")
                #4 Tipo de comprobante de origen de la retencion (factura = 01,  Orden de pago = 03...)
                if tiene_factura:
                    output += str(type_comprobante.get(str(document_type.report_name),"1")).zfill(2)  
                else:
                    output += str(type_comprobante.get('ORDEN DE PAGO',"03")).zfill(2)

                #5 Letra del comprobante de la retención    
                output += str(letraComprobante)         
                #6 Numero del comprobante de la retención (nro de la factura)
                output += str(numeroComprobante).zfill(16)
                #7 Fecha del comprobante
                if tiene_factura:
                    output += str(comprobante.create_date.strftime('%d/%m/%Y')).replace("-","/")
                else:
                    output += str(line.fecha.strftime('%d/%m/%Y')).replace("-","/")
                #8 Monto total del comprobante
                output += str(monto_formateado).zfill(16)
                #9 Nro certificado interno
                nro_certificado = str(nro_certificado).ljust(16) if not nro_certificado else str(nro_certificado).ljust(16)
                output += str(nro_certificado).ljust(16)
                
                #10 Tipo de documento del retenido
                output += str(type_document_partner.get(retenido.l10n_latam_identification_type_id.name, " "))
                #11 Nro documento del retenido
                output += str("").ljust(11) if not retenido.vat else str(retenido.vat).replace("-","").ljust(11)
                
                if type_doc_partner == 3:                                              
                    if num_sitib == "local":
                        num_sitib = 1    
                        num_iibb = str("").zfill(11) if not retenido.l10n_ar_gross_income_number else retenido.l10n_ar_gross_income_number.replace("-", "").zfill(11)
                    elif num_sitib == "multilateral":
                        num_sitib = 2
                        num_iibb = str(retenido.vat).replace("-", "").zfill(11)                    
                    else:
                        num_sitib = 4
                        num_iibb = str("").zfill(11)                        
                else:                    
                    num_sitib = 4
                    num_iibb = str("").zfill(11) 
                
                
                #12 Situacion IIBB retenido
                output += str(num_sitib)
                #13 Nro IIBB Retenido
                output += num_iibb
                #14 Situacion IVA Retenido
                output += " " if not situacion_afip_retenido else situacion_afip_retenido
                #15 Razon Social del retenido
                output += (retenido.name[:30] if retenido.name else "").ljust(30)
                #16 Importe Otros conceptos
                output += str(retention_formateada).zfill(16)
                #17 Importe IVA
                output += str(importe_iva_formateado).zfill(16)
                #18 Monto sujeto a retencion (base imponible)
                output += str(retention_suj_formateada).zfill(16)
                #19 Alicuota de retencion
                output += str(alicuota_formateada).zfill(5)
                #20 Monto de retencion
                output += str(retention_formateada).zfill(16)
                #21 Monto de retencion de nuevo
                output += str(retention_formateada).zfill(16)    
                output += "\n" 
    
        # encode
        data_bytes = output.encode("utf-8")
        result = base64.b64encode(data_bytes)

        # get base url
        base_url = self.env['ir.config_parameter'].get_param('web.base.url')
        attachment_obj = self.env['ir.attachment']
        # create attachment
        nombre_de_archivo = "arciba_rp_" + datetime.now().strftime("%Y%m%d")
        attachment_id = attachment_obj.create(
            {'name': nombre_de_archivo, 'datas': result, 'mimetype': 'text/plain'})
        
        # prepare download url
        download_url = '/web/content/' + str(attachment_id.id) + '?download=true'
        file_url = str(attachment_id.local_url)
        download_url: str(base_url) + file_url

        # download
        return {
            "type": "ir.actions.act_url",
            "url": download_url,
            "target": "new",
        }
        
    def descarga_reporte_nc(self):
        output = ""
        codigo_de_norma = "029"
        id_grupos_impuesto_iva = [86,99,76,49,68,60,55,92]
        
        type_document_partner = {
            "CUIT" : 3,
            "CUIL" : 2,
            "CDI" : 1
        }
        
        type_comprobante = {
            "FACTURA" : 1,
            "NOTA DE DEBITO" : 2,
            "ORDEN DE PAGO" : 3,
            "BOLETA DE DEPOSITO" : 4,
            "LIQUIDACION" : 5,
            "CERT DE OBRA" : 6,
            "RECIBO" : 7,
            "CONT DE LOC DE SERV?": 8,
            "OTRO COMPROBANTE?": 9,
            "FACTURA DE CREDITO ELECTRONICA" : 10,
            "NOTA DE DEBITO ELECTRONICA" : 11,
            "ORDEN DE PAGO COMPR" : 12,
            "OTRO COMPROBANTE?" :13
        }                
        
        
        for line in self:
            current_move_line = self.env["account.move.line"].search([("id","=",line.id)],limit = 1)
            current_move = current_move_line.move_id

            if line.operacion == 1:
                pagoactual = self.env["account.payment"].search([("id","=",line.id)],limit = 1)
                if len(pagoactual.payment_group_id.matched_move_line_ids)>0:
                    comprobante = pagoactual.payment_group_id.matched_move_line_ids[0]
                    payment_group = self.env["account.payment.group"].search([("id","=",pagoactual.payment_group_id.id)], limit = 1)
                    retenido = comprobante.partner_id
                    codigo_de_norma = "029"
                    alicuota = pagoactual.alicuota_ret_iibb_aplicada
                    alicuota_formateada = "{:.2f}".format(pagoactual.alicuota_ret_iibb_aplicada).replace(".", ",")
                    letraComprobante = " " if not comprobante.l10n_latam_document_type_id.l10n_ar_letter else comprobante.l10n_latam_document_type_id.l10n_ar_letter
                    internaltype = str(comprobante.l10n_latam_document_type_id.internal_type)              
                    retencion_deducir_formateada = "{:.2f}".format(payment_group.matched_amount_untaxed).replace(".", ",")
                    retencion_total_formateada = "{:.2f}".format(pagoactual.amount).replace(".", ",")

                    if internaltype == "credit_note": 
                        numeroNC = int(''.join(filter(str.isdigit, str(pagoactual.move_id.name))))
                        output += str(comprobante.move_name)
                        output += str(line.operacion)
                        output += str(numeroNC).zfill(12)
                        output += str(comprobante.create_date.strftime('%d/%m/%Y')).replace("-","/")                      
                        output += str(retencion_total_formateada).zfill(16)
                        output += str(nro_certificado).ljust(16)
                        output += str("01")
                        output += str(letraComprobante) 
                        output += str(numeroNC).zfill(16)#Revisar
                        output += str("").zfill(11) if not retenido.vat else str(retenido.vat).replace("-","").zfill(11)
                        output += str(codigo_de_norma)
                        output += str(line.fecha.strftime('%d/%m/%Y')).replace("-","/")                        
                        output += str(retencion_deducir_formateada).zfill(16)
                        output += str(alicuota_formateada)                     
                        output += "\n" 
            else:
                #PROCESO PERCEPCION
                #La percepción aplicada es un apunte contable de un impuesto en una linea de una factura
                #Obtengo la factura donde se aplicó la percepción
                
                importe_percepcion = current_move_line.amount_currency

                #SOLO PARA MIGRACION INICIAL, contemplo NCs cargadas en otros diarios sin tipo de factura.
                if current_move.id in [763]:
                    current_move.l10n_latam_document_type_id = self.env["l10n_latam.document.type"].search([("id","=",3)], limit = 1)

                #raise ValidationError(_("current_move.l10n_latam_document_type_id: {}".format(current_move.l10n_latam_document_type_id)))
                
                internaltype = str(current_move.l10n_latam_document_type_id.internal_type)

                if not internaltype == 'credit_note':
                    continue

                #Recupero la factura
                factura_relacionada = current_move

                #Ya teniendo la factura, obtengo los apuntes para distinguir IVA, Base imponible, etc
                apuntes_factura = factura_relacionada.line_ids

                #raise ValidationError(_("apuntes_factura: {}".format(apuntes_factura)))

                monto_iva = 0
                base_imponible = 0
                monto_total = 0
                
                #base_imponible = [x for x in list(apuntes_factura) if x.tax_base_amount  > 0][0].tax_base_amount 
                base_imponible = factura_relacionada.amount_untaxed
                lineas_iva = [x for x in list(apuntes_factura) if x.tax_group_id.id in id_grupos_impuesto_iva]
                if lineas_iva:
                    monto_iva = lineas_iva[0].amount_currency
                    
                #monto_total = [x for x in list(apuntes_factura) if x.credit > 0][0].credit
                monto_total = current_move.amount_total

                #raise ValidationError(_("current_move.partner_id: {}".format(current_move.id)))

                alicuota_percepcion = (importe_percepcion/base_imponible)*100
                alicuota_percepcion = round(alicuota_percepcion, 2)

                #raise ValidationError(_("alicuota_retencion: {}".format(alicuota_retencion)))
                
                #pagos_asociados = self.env["account.move.line"].search([("move_id","=",line.move_id)])
                importe_iva = monto_iva

                tiene_factura = True
                document_type = self.env["l10n_latam.document.type"].search([("id","=",current_move.l10n_latam_document_type_id.id)], limit = 1)
                comprobante = current_move
                letraComprobante = " " if not comprobante.l10n_latam_document_type_id.l10n_ar_letter else comprobante.l10n_latam_document_type_id.l10n_ar_letter
                numeroComprobante = int(''.join(filter(str.isdigit, str(comprobante.name))))
                
                #raise ValidationError(_("document_type: {}".format(document_type)))

                retenido = current_move.partner_id
                responsabilidadAfip = retenido.l10n_ar_afip_responsibility_type_id
                
                if responsabilidadAfip.code == '4':
                    situacion_afip_retenido = '3'
                elif responsabilidadAfip.code == '6':
                    situacion_afip_retenido = '4'
                else:
                    situacion_afip_retenido = responsabilidadAfip.code                
                
                alicuota_formateada = "{:.2f}".format(float(alicuota_percepcion)).replace(".", ",")
                
                #raise ValidationError(_("alicuota_retencion: {}".format(numeroComprobante)))

                num_sitib = retenido.l10n_ar_gross_income_type or " "
                importe_iva_formateado = "{:.2f}".format(importe_iva).replace(".", ",")
                monto_formateado = "{:.2f}".format(round(monto_total,2)).replace(".", ",")
                
                retention_suj_formateada = "{:.2f}".format(base_imponible).replace(".", ",")
                retention_formateada =  "{:.2f}".format(importe_percepcion).replace(".", ",")                
                alicuota_formateada = "{:.2f}".format(alicuota_percepcion).replace(".", ",")
                letraComprobante = " " if not comprobante.l10n_latam_document_type_id.l10n_ar_letter else comprobante.l10n_latam_document_type_id.l10n_ar_letter
                type_doc_partner  = type_document_partner.get(retenido.l10n_latam_identification_type_id.name, " ")
                num_iibb = ""
                nro_certificado = current_move_line.id
                numeros = re.findall(r'\d+', str(comprobante.name))
                numeroComprobante = numeros[0]+ numeros[1]
                importe_otros_conceptos = "{:.2f}".format(0).replace(".", ",")                                
                
                #1 Tipo de operacion (1 = Retencion, 2 = Percepcion)
                output += str(line.operacion)
                #2 Codigo de norma, fijo en "029"
                output += codigo_de_norma #2
                #3 Fecha contable de la retención/percepción
                output += str(line.fecha.strftime('%d/%m/%Y')).replace("-","/")
                #4 Tipo de comprobante de origen de la retencion (factura = 01,  Orden de pago = 03...)
                if tiene_factura:
                    output += str(type_comprobante.get(str(document_type.report_name),"1")).zfill(2)  
                else:
                    output += str(type_comprobante.get('ORDEN DE PAGO',"03")).zfill(2)

                #5 Letra del comprobante de la retención    
                output += str(letraComprobante)         
                #6 Numero del comprobante de la retención (nro de la factura)
                output += str(numeroComprobante).zfill(16)
                #7 Fecha del comprobante
                if tiene_factura:
                    output += str(comprobante.create_date.strftime('%d/%m/%Y')).replace("-","/")
                else:
                    output += str(line.fecha.strftime('%d/%m/%Y')).replace("-","/")
                #8 Monto total del comprobante
                output += str(monto_formateado).zfill(16)
                #9 Nro certificado interno
                nro_certificado = str(nro_certificado).ljust(16) if not nro_certificado else str(nro_certificado).zfill(16)
                output += str(nro_certificado).zfill(16)                
                #10 Tipo de documento del retenido
                output += str(type_document_partner.get(retenido.l10n_latam_identification_type_id.name, " "))
                #11 Nro documento del retenido
                output += str("").ljust(11) if not retenido.vat else str(retenido.vat).replace("-","").ljust(11)
                
                if type_doc_partner == 3:                                              
                    if num_sitib == "local":
                        num_sitib = 1    
                        num_iibb = str("").zfill(11) if not retenido.l10n_ar_gross_income_number else retenido.l10n_ar_gross_income_number.replace("-", "").zfill(11)
                    elif num_sitib == "multilateral":
                        num_sitib = 2
                        num_iibb = str(retenido.vat).replace("-", "").zfill(11)                    
                    else:
                        num_sitib = 4
                        num_iibb = str("").zfill(11)                        
                else:                    
                    num_sitib = 4
                    num_iibb = str("").zfill(11) 
                #12 Situacion IIBB retenido
                output += str(num_sitib)
                #13 Nro IIBB Retenido
                output += num_iibb
                #14 Situacion IVA Retenido
                output += " " if not situacion_afip_retenido else situacion_afip_retenido
                #15 Razon Social del retenido
                output += (retenido.name[:30] if retenido.name else "").ljust(30)
                #16 Importe Otros conceptos
                output += importe_otros_conceptos.zfill(16)
                #17 Importe IVA
                output += str(importe_iva_formateado).zfill(16)
                #18 Monto sujeto a retencion (base imponible)
                output += str(retention_suj_formateada).zfill(16)
                #19 Alicuota de retencion
                output += str(alicuota_formateada).zfill(5)
                #20 Monto de retencion
                output += str(retention_formateada).zfill(16)
                #21 Monto de retencion de nuevo
                output += str(retention_formateada).zfill(16)    
                output += "\n" 
    
        
        # output is where you have the content of your file, it can be
        # any type of content
        #output  = "123\n321"

        _logger.error('output')
        _logger.error(output)
        # encode
        data_bytes = output.encode("utf-8")
        result = base64.b64encode(data_bytes)
        # get base url
        base_url = self.env['ir.config_parameter'].get_param('web.base.url')
        attachment_obj = self.env['ir.attachment']
        # create attachment
        nombre_de_archivo = "arciba_nc_" + datetime.now().strftime("%Y%m%d")
        attachment_id = attachment_obj.create(
            {'name': nombre_de_archivo, 'datas': result, 'mimetype': 'text/plain'})
        # prepare download url
        download_url = '/web/content/' + str(attachment_id.id) + '?download=true'
        file_url = str(attachment_id.local_url)
        #file_url = str(attachment_id.url) 
        #file_url = str(attachment_id.website_url)
        
        #download_url: str(base_url) + str(download_url)
        
        download_url: str(base_url) + file_url
        # download
        return {
            "type": "ir.actions.act_url",
            "url": download_url,
            "target": "new",
        }