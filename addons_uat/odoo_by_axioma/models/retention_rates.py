from odoo import models, fields, api

class RetentionRates(models.Model):
    _name = 'tax.rates.retention'
    _description = 'Alicuotas de retenciones de ganancias'

    regime = fields.Char('Número de régimen')
    concept_index = fields.Char(string='Indice/anexo de concepto')
    concept_description = fields.Char(string='Descripción del concepto')
    enrolled_rate = fields.Float(string='Alícuota inscriptos')
    unenrolled_rate = fields.Float(string='Alícuota no inscriptos')
    min_not_taxable = fields.Integer('Mínimo no sujeto a retención')
    enrolled_depends_scale = fields.Boolean(string='Depende de escala')
    active = fields.Boolean(string='Activo')
    name = fields.Char(string='Nombre', compute='_compute_name', store=True)

    @api.depends('regime', 'concept_description')
    def _compute_name(self):
        for record in self:
            record.name = f" Reg {record.regime} - {record.concept_description}"