from odoo import models, fields, api, exceptions
from odoo.exceptions import ValidationError


from odoo.http import request
import logging

_logger = logging.getLogger(__name__)

        
class CurrencyModel(models.Model):
    _name = 'currency.model'
    _description = 'Descripción de mi modelo'

    moneda = fields.Many2one(
        'res.currency', string='moneda', compute='compute_values'
    )

    nombre = fields.Char(string='nombre', compute='compute_values')

    fecha = fields.Char(string='fecha', compute='compute_values')

    field = fields.Char(string='field')
    
    def execute_menu_action(self):
        self.moneda.update_dolarbna()
        latest_currency = self.env['res.currency.rate'].search([], order='name desc', limit=1)
        fecha = latest_currency.name
        formatted_date = fecha.strftime('%d-%m-%Y')
        raise exceptions.ValidationError(
                "A la fecha de %s, el valor del dólar es %s" % (formatted_date, latest_currency.inverse_company_rate)
            )
        
        
    @api.depends('field')
    def compute_values(self):
        #self.moneda.update_dolarbna()
        latest_currency = self.env['res.currency.rate'].search([], order='name desc', limit=1)
        currency_usd = self.env['res.currency'].search([('name', '=', 'USD')], limit=1)

        for line in self:
            if currency_usd:
                line.moneda = currency_usd
            else:
                raise ValidationError("No está configurada la cotización de la moneda USD")

            line.nombre = latest_currency.inverse_company_rate
            fecha = latest_currency.name
            formatted_date = fecha.strftime('%d-%m-%Y')
            line.fecha = formatted_date