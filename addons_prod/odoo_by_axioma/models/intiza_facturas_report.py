from odoo import models, fields
from datetime import datetime, date
import io
import base64
from odoo.tools.misc import xlsxwriter
import logging
_logger = logging.getLogger(__name__)
class IntizaFacturasReport(models.TransientModel):
    _name = 'intiza.facturas.report'
    _description = 'Generador Excel - Facturas Intiza'

    file_data = fields.Binary('Archivo Excel', readonly=True)
    file_name = fields.Char('Nombre del Archivo', readonly=True)

    def generar_excel_facturas(self):
        _logger.error("entro generar_excel_facturas")
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('Facturas')

        # Ancho de columnas (opcional)
        worksheet.set_column(0, 12, 20)

        # Encabezados según Intiza
        columnas = [
            'CodigoClienteCC', 'NombreClienteCC', 'CodigoCliente', 'NombreCliente',
            'TipoFactura', 'LetraFactura', 'PuntoVentaFactura', 'NumeroFactura',
            'Servicio', 'FechaEmision', 'FechaVencimiento', 'MontoCuota','SaldoPendiente', 'Cuota'
        ]
        formato_encabezado = workbook.add_format({'bold': True, 'bg_color': '#D9D9D9', 'align': 'center'})
        for col, nombre in enumerate(columnas):
            worksheet.write(0, col, nombre, formato_encabezado)

        # Buscar facturas emitidas hoy
        hoy = date.today()
        facturas = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('amount_residual', '>', 0)
        ])


        fila = 1

        for factura in facturas:
            partner = factura.partner_id
            fecha_emision = factura.invoice_date.strftime('%d/%m/%Y') if factura.invoice_date else ''
            letra = factura.l10n_latam_document_type_id.l10n_ar_letter
            tipo_factura = 'FC'
            punto_venta = ''
            numero_factura = ''
            if factura.name and '-' in factura.name:
                partes_nombre = factura.name.split(' ')
                if len(partes_nombre) == 2:
                    prefijo = partes_nombre[0]
                    numero_completo = partes_nombre[1]
                    if '-' in numero_completo:
                        punto_venta, numero_factura = numero_completo.split('-')

            servicio_legible = dict(
                self.env['account.move'].fields_get(['servicio'])['servicio']['selection']
            ).get(factura.servicio, '')

            lineas_con_cuota = [l for l in factura.line_ids if l.name and 'cuota #' in l.name.lower()]

            if lineas_con_cuota:
                # Listar cada cuota como antes
                for line in lineas_con_cuota:
                    try:
                        cuota_num = int(line.name.lower().split('cuota #')[1].strip())
                    except (IndexError, ValueError):
                        cuota_num = ''

                    monto_cuota = line.debit or 0.0
                    saldo_pendiente = line.amount_residual
                    fecha_vencimiento = line.date_maturity.strftime('%d/%m/%Y') if line.date_maturity else ''

                    worksheet.write(fila, 0, factura.ref_adm_id.id or '')
                    worksheet.write(fila, 1, factura.ref_adm_id.name or '')
                    worksheet.write(fila, 2, partner.id or '')
                    worksheet.write(fila, 3, partner.name or '')
                    worksheet.write(fila, 4, tipo_factura)
                    worksheet.write(fila, 5, letra)
                    worksheet.write(fila, 6, punto_venta)
                    worksheet.write(fila, 7, numero_factura)
                    worksheet.write(fila, 8, servicio_legible)
                    worksheet.write(fila, 9, fecha_emision)
                    worksheet.write(fila, 10, fecha_vencimiento)
                    worksheet.write(fila, 11, monto_cuota)
                    worksheet.write(fila, 12, saldo_pendiente)
                    worksheet.write(fila, 13, cuota_num)
                    fila += 1
            else:
                # Registrar la factura aunque no tenga cuotas
                fecha_vencimiento = factura.invoice_date_due.strftime('%d/%m/%Y') if factura.invoice_date_due else ''
                worksheet.write(fila, 0, factura.ref_adm_id.id or '')
                worksheet.write(fila, 1, factura.ref_adm_id.name or '')
                worksheet.write(fila, 2, partner.id or '')
                worksheet.write(fila, 3, partner.name or '')
                worksheet.write(fila, 4, tipo_factura)
                worksheet.write(fila, 5, letra)
                worksheet.write(fila, 6, punto_venta)
                worksheet.write(fila, 7, numero_factura)
                worksheet.write(fila, 8, servicio_legible)
                worksheet.write(fila, 9, fecha_emision)
                worksheet.write(fila, 10, fecha_vencimiento)  # <-- aquí
                worksheet.write(fila, 11, factura.amount_total)
                worksheet.write(fila, 12, factura.amount_residual)
                worksheet.write(fila, 13, '')  # cuota vacía
                fila += 1



    
        workbook.close()
        output.seek(0)
        nombre_archivo = f'Facturas_Intiza_{datetime.now().strftime("%Y%m%d")}.xlsx'

        output.seek(0)
        contenido_excel = output.read()
        nombre_archivo = f'Facturas_Intiza_{datetime.now().strftime("%Y%m%d")}.xlsx'

        self.write({
            'file_data': base64.b64encode(contenido_excel),
            'file_name': nombre_archivo,
        })
        self.env['intiza.facturas.archivo'].create({
            'file_data': base64.b64encode(contenido_excel),
            'file_name': nombre_archivo,
            'fecha': hoy,
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'intiza.facturas.report',
            'view_mode': 'form',
            'name': 'Exportar Facturas - Intiza',
            'target': 'new',
            'res_id': self.id,
        }
