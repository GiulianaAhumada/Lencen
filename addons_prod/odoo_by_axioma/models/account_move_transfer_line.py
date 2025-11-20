from odoo import models, fields, api
from odoo.exceptions import UserError
import logging
_logger = logging.getLogger(__name__)

class AccountMoveTransferLine(models.TransientModel):
    _name = 'account.move.transfer.line'
    _description = 'Línea de transferencia de facturas'

    wizard_id = fields.Many2one('account.move.transfer.wizard', required=True)
    move_id = fields.Many2one('account.move', required=True, string="Factura")
    partner_id = fields.Many2one(related='move_id.partner_id', store=True, readonly=True)
    ref_adm_id = fields.Many2one(
    comodel_name='res.partner',
    related='move_id.partner_id.ref_adm_id',
    string="REF (ADM)",
    readonly=True,
    store=True
    )
    amount_to_transfer = fields.Monetary(string="Monto a transferir", currency_field='currency_id')
    currency_id = fields.Many2one(related='move_id.currency_id', readonly=True)

class AccountMoveTransferWizard(models.TransientModel):
    _name = 'account.move.transfer.wizard'
    _description = 'Asistente para transferencias de dinero'

    line_ids = fields.One2many('account.move.transfer.line', 'wizard_id', string="Facturas")

    def action_transfer_money(self):
        move_model = self.env['account.move']
        journal = self.env['account.journal'].search([('code', '=', 'FXADM')], limit=1)
        if not journal:
            raise UserError("No se encontró el diario con código FXADM.")


        # Buscar cuentas contables por código
        cuenta_adm = self.env['account.account'].search([('code', '=', '1.1.3.01.011')], limit=1)
        cuenta_partner = self.env['account.account'].search([('code', '=', '1.1.3.01.010')], limit=1)

        if not cuenta_adm or not cuenta_partner:
            raise UserError("No se encontraron las cuentas contables necesarias (1.1.3.01.011 y 1.1.3.01.010).")

        for line in self.line_ids:
            if not line.ref_adm_id:
                _logger.error(f"[TRANSFERENCIA] Línea sin REF ADM: {line.move_id.name}")
                continue

            move = line.move_id

            # ✅ Validar usando el campo saldo_ref_adm directamente (positivo)
            saldo_disponible = abs(move.saldo_ref_adm or 0.0)

            if saldo_disponible < line.amount_to_transfer:
                raise UserError(
                    f"El contacto REF (ADM) '{line.ref_adm_id.name}' no tiene saldo suficiente para transferir.\n"
                    f"Saldo disponible: ${saldo_disponible:.2f} - Monto solicitado: ${line.amount_to_transfer:.2f}"
                )

            # Crear asiento contable
            move_vals = {
                'journal_id': journal.id,
                'date': fields.Date.today(),
                'ref': f'Transferencia desde {line.ref_adm_id.name}',
                'line_ids': [
                    (0, 0, {
                        'account_id': cuenta_partner.id,
                        'partner_id': line.partner_id.id,
                        'credit': line.amount_to_transfer,
                        'name': 'CLIENTE',
                    }),
                    (0, 0, {
                        'account_id': cuenta_adm.id,
                        'partner_id': line.ref_adm_id.id,
                        'debit': line.amount_to_transfer,
                        'name': 'REF (ADM)',
                    }),
                ]
            }
            move_model.create(move_vals).action_post()
