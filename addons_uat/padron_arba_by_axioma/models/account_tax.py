from odoo import models, fields, api

class CustomAccountTax(models.Model):
    _inherit = 'account.tax'
    is_perception = fields.Boolean('Es percepción/retención?')