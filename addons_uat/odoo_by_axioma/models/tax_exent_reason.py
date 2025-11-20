from odoo import models, fields, api

class TaxExentReason(models.Model):
    _name = 'sale.order.taxexent'
    _description = 'Motivo de exento IIBB'

    id_motivo = fields.Integer('Id Motivo')
    id_agrupamiento = fields.Char(string='Agrupamiento')
    descripcion = fields.Char(string='Descripción')
    is_tax_exent = fields.Boolean(string="¿Es exento de impuestos?")
    name = fields.Char(string='Nombre', compute='_compute_name', store=True)
    @api.depends('descripcion')
    def _compute_name(self):
        for record in self:
            record.name = record.descripcion
