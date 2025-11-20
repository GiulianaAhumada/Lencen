from odoo import models, fields
from datetime import datetime
import io
import base64
from odoo.tools.misc import xlsxwriter


class IntizaContactosReport(models.TransientModel):
    _name = 'intiza.contactos.report'
    _description = 'Generador Excel - Contactos Intiza'

    file_data = fields.Binary('Archivo Excel', readonly=True)
    file_name = fields.Char('Nombre del Archivo', readonly=True)

    def generar_excel_contactos(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('Contactos')

        # Establecer anchos de columna
        worksheet.set_column(0, 0, 15)   # CodigoClienteCC
        worksheet.set_column(1, 1, 25)   # NombreClienteCC
        worksheet.set_column(2, 2, 30)   # DomicilioClienteCC
        worksheet.set_column(3, 3, 20)   # Localidad
        worksheet.set_column(4, 5, 15)   # Telefono1 y Telefono2
        worksheet.set_column(6, 6, 25)   # Email1
        worksheet.set_column(7, 8, 20)   # Vendedor, Ejecutivo
        worksheet.set_column(9, 9, 25)   # Comercializadora
        worksheet.set_column(10, 10, 10) # Retorno
        worksheet.set_column(11, 11, 20) # Envio Automatico

        # Formato encabezado
        formato_encabezado = workbook.add_format({
            'bold': True,
            'bg_color': '#D9D9D9',
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })

        # Encabezados
        columnas = [
            'CodigoClienteCC', 'NombreClienteCC', 'DomicilioClienteCC', 'Localidad',
            'Telefono1', 'Telefono2', 'Email1', 'Vendedor', 'Ejecutivo',
            'Comercializadora', 'Descuento', 'Envio Automatico'
        ]
        for col, nombre in enumerate(columnas):
            worksheet.write(0, col, nombre, formato_encabezado)

        # Contactos con perfil administrador
        admin_titles = self.env['res.partner.title'].search([('name', 'ilike', 'admin')])
        contactos = self.env['res.partner'].search([
            ('active', '=', True),
            ('title', 'in', admin_titles.ids)
        ])

        for fila, contacto in enumerate(contactos, start=1):
            worksheet.write(fila, 0, contacto.id or '')
            worksheet.write(fila, 1, contacto.name or '')
            worksheet.write(fila, 2, contacto.street or '')
            worksheet.write(fila, 3, contacto.city or '')
            worksheet.write(fila, 4, contacto.phone or '')
            worksheet.write(fila, 5, contacto.mobile or '')
            worksheet.write(fila, 6, contacto.email or '')
            worksheet.write(fila, 7, contacto.user_id.name or '')
            worksheet.write(fila, 8, contacto.ejecutivo_id.name or '')
            worksheet.write(fila, 9, contacto.nombre_empresa or '')
            worksheet.write(fila, 10, contacto.retorno or 0.0)
            worksheet.write(fila, 11, 'Sí' if contacto.envio_automatico else 'No')

        workbook.close()
        output.seek(0)

        nombre_archivo = f'Contactos_Intiza_{datetime.now().strftime("%Y%m%d")}.xlsx'

        self.write({
            'file_data': base64.b64encode(output.read()),
            'file_name': nombre_archivo,
        })

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'intiza.contactos.report',
            'view_mode': 'form',
            'name': 'Exportar Contactos - Intiza',
            'target': 'new',
            'res_id': self.id,
        }
