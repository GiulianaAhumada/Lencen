from odoo import models, fields, api
import logging
_logger = logging.getLogger(__name__)

class CustomStockMoveLine(models.Model):
    _inherit = "stock.move.line"

    factura = fields.Char('Factura')
    detalle = fields.Char('Detalle')
 


