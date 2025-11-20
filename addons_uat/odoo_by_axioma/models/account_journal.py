from odoo import models, fields, api

class AccountJournal(models.Model):
    _inherit = "account.journal"

    es_informal = fields.Boolean(string="Es Informal", default=False)

    journal_retention_type = fields.Selection(
    [('ret_iibb', 'Retención IIBB'),('ret_gan', 'Retención Ganancias'), ('ret_suss', 'Retención SUSS')],string="Tipo de retención",
    change_default=True,
    )    
    journal_retention_application_type = fields.Selection(
    [('aplicada', 'Retenciones Aplicadas'),('sufrida', 'Retenciones Sufridas')],string="Tipo de aplicacion de retencion",
    )        
    @api.depends('name','company_id')
    def _compute_display_name(self):
        result = []
        for journal in self:
            name = f"{journal.name} ({journal.company_id.name})" if journal.company_id else journal.name
            journal.display_name = name