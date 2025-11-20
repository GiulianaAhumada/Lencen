from odoo import models, api, fields, tools
import csv
import base64
import io
from odoo.exceptions import ValidationError,UserError
import logging
from datetime import date

_logger = logging.getLogger(__name__)

class Arba(models.Model):
    _name = 'arba.padron'
    _description = 'Padron de Arba'

    cuit = fields.Char('CUIT', readonly=True)
    cuit_dashed = fields.Char('CUIT dashed', readonly=True)
    percepcion = fields.Float('Percepcion', readonly=True)
    retencion = fields.Float('Retencion', readonly=True)
    fecha_desde = fields.Date(string="Fecha desde")
    fecha_hasta = fields.Date(string="Fecha hasta")
    partner_updated = fields.Boolean('Partner Updated', readonly=True)
    data = fields.Text('Detalle', readonly=True)
    message = fields.Char('Resultado', readonly=True)

 
