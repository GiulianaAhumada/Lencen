from odoo import api, fields, models, tools, _
import base64
import re
import logging
from datetime import datetime
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class AfipSicoreReport(models.Model):
    _name = "afip.sicore.report"
    _auto = False

    id = fields.Char(string='Id interno')
    importe = fields.Float(string='Importe')
    
    partner = fields.Many2one('res.partner',string='Partner')
    fecha = fields.Datetime('Fecha')
    move_name = fields.Char(string='Nombre apunte contable')

    #Campos que quedaron pero no se usan mas
    regimen = fields.Many2one('tax.rates.retention', string='Retención ganancias')
    base_imponible = fields.Float(string='Base imponible')
    importe_comprobante = fields.Float(string='Importe comprobante')
    
    @api.model
    def init(self):
        """ Reporte SICORE """
        tools.drop_view_if_exists(self._cr, 'afip_sicore_report')
        self._cr.execute(""" CREATE VIEW afip_sicore_report AS (
        SELECT
                1 as operacion,
                'Retencion' as tipo_operacion,
                aml.amount_currency as importe,
                aml.id as id,
                aml.move_id as move_id,
                am.partner_id as partner,
                aml.date as fecha,
                aml.move_name as move_name,
                aml.amount_currency as importe_comprobante,
                0 as regimen,
                0 as base_imponible
                
            FROM account_move_line as aml
            INNER JOIN account_move am on am.id = aml.move_id
            INNER JOIN account_journal AS aj ON aj.id = am.journal_id
            WHERE aml.amount_currency != 0
                AND aml.account_id = 637
                AND aj.type IN ('bank', 'cash')
                AND am.state = 'posted'
                AND am.partner_id is not null
                AND am.create_date is not null
        )""")
        
 

    def descarga_reporte_rp(self):
        
        output = ''
        for line in self:
            current_move_line = self.env["account.move.line"].search([("id","=",line.id)],limit = 1)
            current_move = current_move_line.move_id
            importe_retencion = current_move_line.amount_currency * -1
            
            fecha = str(line.fecha.strftime('%d/%m/%Y').replace("-","/"))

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

            #Recupero la factura
            factura_relacionada = apuntes_relacionados[0].move_id

            #Ya teniendo la factura, obtengo los apuntes para distinguir Ganancias, Base imponible, etc
            apuntes_factura = factura_relacionada.line_ids

            base_imponible = 0
            monto_total = 0

            base_imponible = factura_relacionada.amount_untaxed
            monto_total    = factura_relacionada.amount_total
            #base_imponible = [x for x in list(apuntes_factura) if x.price_total > 0][0].price_total
            #monto_total = [x for x in list(apuntes_factura) if x.credit > 0][0].credit

            #raise ValidationError(_("Se procesaron: {}".format(importe_retencion)))
            
            monto_formateado = "{:.2f}".format(importe_retencion).replace(".", ",")
            monto_total_formateado = "{:.2f}".format(monto_total).replace(".", ",")
            base_imponible = "{:.2f}".format(base_imponible).replace(".", ",")
            codigo_comprobante = "06"                                 
            fecha_comprombante = fecha                                
            numero_comprobante = str(line.id).zfill(16)             

            importe_comprobante = str(monto_formateado).zfill(16)
            codigo_impuesto = "0217"          

            
            codigo_regimen = str(line.partner.sale_tax_profit.regime).zfill(3)     

            
            
            codigo_operacion = "1" # 1=retenciones

            base_calculo = str(base_imponible).zfill(14)
            
            fecha_emision = fecha                                     
            codigo_condicion = "01"                                   
            retencion_practicada = "0"           

            importe_retencion = "{:.2f}".format(importe_retencion).replace(".", ",")
            importe_retencion = str(importe_retencion).zfill(14)
            
            porcentaje_exclusion = "000,00"                           
            fecha_boletin = "01/12/1998"                               
            tipo_documento = "80"                                      
            numero_documento = str(line.partner.vat).replace("-", "").zfill(11)        
            numero_certificado = str(line.id).zfill(14)                                
            
            output += codigo_comprobante + fecha_comprombante + numero_comprobante + importe_comprobante + codigo_impuesto + codigo_regimen + codigo_operacion + base_calculo + fecha_emision + codigo_condicion + retencion_practicada + importe_retencion + porcentaje_exclusion + " " * 10 + tipo_documento + numero_documento + " " * 9 + numero_certificado
            output += "\n"
            
        
        # encode
        data_bytes = output.encode("utf-8")
        result = base64.b64encode(data_bytes)
        _logger.error(result)
        # get base url
        base_url = self.env['ir.config_parameter'].get_param('web.base.url')
        attachment_obj = self.env['ir.attachment']
        # create attachment
        nombre_de_archivo = "sicore_" + datetime.now().strftime("%Y%m%d")
        attachment_id = attachment_obj.create(
            {'name': nombre_de_archivo, 'datas': result, 'mimetype': 'text/plain'})
        # prepare download url
        download_url = '/web/content/' + str(attachment_id.id) + '?download=true'
        file_url = str(attachment_id.local_url)
        #file_url = str(attachment_id.url) 
        #file_url = str(attachment_id.website_url)
        
        #download_url: str(base_url) + str(download_url)
        download_url: str(base_url) + file_url
        _logger.error('sicore')
        _logger.error(download_url)
        # download
        return {
            "type": "ir.actions.act_url",
            "url": download_url,
            "target": "new",
        }
        return