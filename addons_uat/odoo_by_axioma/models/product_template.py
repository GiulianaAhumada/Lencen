from odoo import models, fields, api

class CustomResPartner(models.Model):
    _inherit = 'product.template'
    
    sale_tax_profit = fields.Many2one('tax.rates.retention', string='Régimen ganancias', context={'active_test': False}, domain = [["active","=",True]])