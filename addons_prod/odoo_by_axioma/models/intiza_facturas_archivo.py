from odoo import models, fields
from datetime import date

class IntizaFacturasArchivo(models.Model):  # ✅ CORRECTO
    _name = 'intiza.facturas.archivo'
    _description = 'Archivo generado para facturas Intiza'

    file_data = fields.Binary('Archivo Excel', readonly=True)
    file_name = fields.Char('Nombre del Archivo', readonly=True)
    fecha = fields.Date('Fecha de generación', default=date.today, readonly=True)
