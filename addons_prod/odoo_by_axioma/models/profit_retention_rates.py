from odoo import models, fields, api

class ProfitRetentionRates(models.Model):
    _name = 'tax.rates.profit'
    _description = 'Alicuotas de retenciones de ganancias según escala en RG4525'

    from_amount = fields.Integer('Monto desde')
    to_amount = fields.Integer('Monto hasta')
    fixed_amount = fields.Integer('Monto fijo')
    plus_rate = fields.Integer('Alícuota retención')
    min_amount_ret = fields.Integer('Base minima imponible de retención')
    
    name = fields.Char(string='Nombre', compute='_compute_name', store=True)

    @api.depends('from_amount', 'to_amount')
    def _compute_name(self):
        for record in self:
            record.name = f"{record.from_amount} + {record.to_amount}"