from odoo import api, fields, models, _
from contextlib import contextmanager
from odoo.exceptions import ValidationError
import copy
import logging


_logger = logging.getLogger(__name__)

class CustomAccountMove(models.Model):
    _inherit = 'account.move'  
    contador_cambios = fields.Integer('Contador de Cambios', default=0)        
    

    def action_post (self):
        for line in self:
            line.invoice_line_ids.update_partner_tax()
            
        super(CustomAccountMove, self).action_post()
    
    def action_register_payment(self):   
        view_id = self.env.ref('odoo_by_axioma.recibos_de_pago_form' if self.move_type == 'out_invoice' else 'odoo_by_axioma.ordenes_pagos_form').id
        if self.move_type == 'in_refund':
            return {
                'name': _('Register Payment'),
                'res_model': 'account.payment.register',
                'view_mode': 'form',
                'context': {
                    'active_model': 'account.move',
                    'active_ids': self.ids,
                },
                'target': 'new',
                'type': 'ir.actions.act_window',
            }
        
        return {
            'res_model': 'account.payment.group',
            'view_mode': 'form',
            'view_id': view_id,
            'company_id': self.company_id,
            'context': {
                'default_partner_id': self.partner_id.id,
                'default_move_type': self.move_type,
                'default_related_move': self.id,
                'default_company_id': self.company_id.id,
                'default_document_number': self.name,
                
            },
            'target': 'current',
            'type': 'ir.actions.act_window',
        }
        

    

    
    # journal_id = fields.Many2one(
    #     'account.journal',
    #     string='Journal',
    #     inverse='_inverse_journal_id', store=True, readonly=False, precompute=True,
    #     required=True,
    #     states={'draft': [('readonly', False)]},
    #     check_company=False,
    #     domain="[('id', 'in', suitable_journal_ids)]",
    # )

    # #Habilita la facturación a diarios de una empresa B desde una empresa A
    # @api.depends('company_id', 'invoice_filter_type_domain')
    # def _compute_suitable_journal_ids(self):
    #     for m in self:
    #         journal_type = m.invoice_filter_type_domain or 'general'
    #         domain = [('type', '=', journal_type)]
    #         m.suitable_journal_ids = self.env['account.journal'].search(domain)  
            


    @api.onchange('partner_id')
    def update_parter_tax(self):
        #Actualizo la alicuota del partner en base a lo cargado en el padron
        for line in self:
            line.partner_id.actualizar_alicuotas()
            
        for line in self.invoice_line_ids:
            line.update_partner_tax()



    # @api.onchange('journal_id')
    # def get_associated_accounts(self):
    #     es_tributa = self.company_id.tributa 
    #     #records = self.env['account.analytic.line'].search([])
    #     #filtered_fields = records.filtered(lambda r: r.code == account_move_code and r.company_id == account_move_company)
   
    #     for invoice_line in self.invoice_line_ids:
    #         account_move_company= self.journal_id.company_id

    #         for key, value in (invoice_line.analytic_distribution or {}).items():

    #             key_int = int(key)
    #             model_analytics = self.env['account.analytic.account'].search([])
    #             id_cuenta_analitica = model_analytics.filtered(lambda r: r.id == key_int)
    #             cuenta_analitica_company_correcta = model_analytics.filtered(lambda r: r.name == id_cuenta_analitica.name and r.company_id == account_move_company)
    #             analytic_distribution = invoice_line.analytic_distribution or {}
            

    #             # Clave antigua y nueva
    #             old_key = key
    #             new_key = cuenta_analitica_company_correcta.id
            
    #             # Si la clave antigua existe, muevo el valor a la nueva clave
    #             if old_key in analytic_distribution:
    #                 analytic_distribution[new_key] = analytic_distribution.pop(old_key)
            
    #             # Guardar los cambios directamente en el campo
    #             invoice_line.write({'analytic_distribution': analytic_distribution})
                
                
            
    #         account_move_code = invoice_line.account_id.code
            
    #         records = self.env['account.account'].search([])
    #         filtered_fields = records.filtered(lambda r: r.code == account_move_code and r.company_ids == account_move_company)
    #         if len(filtered_fields) > 0:
    #             invoice_line.account_id = filtered_fields
                
    #         #account_move_company = invoice_line.company_id
            
    #         if es_tributa == False:
    #             records = self.env['account.tax'].search([])
    #             iva_ventas = records.filtered(lambda r: r.name == 'IVA 0%' and r.company_id == account_move_company and r.type_tax_use == 'sale')
    #             iva_doc_tipo_C = records.filtered(lambda r: r.name == 'IVA No Corresponde' and r.company_id == account_move_company and r.type_tax_use == 'purchase')
    #             iva_compras = records.filtered(lambda r: r.name == 'IVA 0%' and r.company_id == account_move_company and r.type_tax_use == 'purchase')
    #             move_type = invoice_line.move_id.move_type
    #             tipo_doc = invoice_line.move_id.l10n_latam_document_type_id.id
               
                
    #             if move_type == 'out_invoice' or move_type == 'out_refund':
    #                 invoice_line.tax_ids = [(6, 0, [])]
    #                 invoice_line.tax_ids = [(4, iva_ventas.id)]
    #             if move_type == 'in_invoice' or move_type == 'in_refund':
    #                 if tipo_doc == 11:
    #                     invoice_line.tax_ids = [(6, 0, [])]
    #                     invoice_line.tax_ids = [(4, iva_doc_tipo_C.id)]
    #                 else:
    #                     invoice_line.tax_ids = [(6, 0, [iva_compras.id])]
    #                 #invoice_line.tax_ids = [(4, iva_compras.id)]
 
    #         else:
    #             invoice_line.tax_ids = invoice_line.product_id.taxes_id.filtered(lambda tax: tax.company_id == invoice_line.move_id.company_id)
    #             move_type = invoice_line.move_id.move_type
    #             if move_type == 'out_invoice':
    #                 if (not invoice_line.move_id.is_tax_exent):
    #                   order_customer = invoice_line.partner_id
    #                   sale_tax = order_customer['sale_tax_perception']
    #                   if sale_tax:
    #                       invoice_line.tax_ids = [(4, sale_tax.id)]
                     
    #     for line in self.line_ids:
            
    #         account_move_company= self.journal_id.company_id
    #         account_move_code = line.account_id.code
            
    #         records = self.env['account.account'].search([])
    #         filtered_fields = records.filtered(lambda r: r.code == account_move_code and r.company_ids == account_move_company)
            
    #         if len(filtered_fields) > 0:
    #             line.account_id = filtered_fields

    #         if account_move_company.name == 'ZIP':
                                
                            
    #             if line.account_id.name == 'IB Ret/perc.realiz.901 CABA':
    #                 line_to_remove = line.id
    #                 self.line_ids = [(3, line_to_remove)]
    #             if line.account_id.name == 'IVA - Débito fiscal':
              
    #                 line_to_remove_2 = line.id

    #                 self.line_ids = [(3, line_to_remove_2)]
    #                     # Si es una cuenta de cliente (receivable) pero no es la de ZIP
    #             if line.account_id.name == 'Clientes':
    #                 # busco cuenta de cliente específica de ZIP por nombre porque codigo no tiene
    #                 cuenta_cliente_zip = self.env['account.account'].search([
    #                     ('name', '=', 'Clientes'),
    #                     ('company_ids', 'in', [account_move_company.id]),
    #                 ], limit=1)
    #                 if cuenta_cliente_zip:
    #                     # elimino linea con cuenta vieja
    #                     self.line_ids = [(3, line.id)]
    #                     #creo línea nueva con misma info, pero cuenta ZIP
    #                     self.line_ids = [(0, 0, {
    #                         'account_id': cuenta_cliente_zip.id,
    #                         'name': line.name,
    #                         'debit': line.debit,
    #                         'credit': line.credit,
    #                         'partner_id': line.partner_id.id,
    #                         'tax_ids': [(6, 0, line.tax_ids.ids)],
    #                     })]
           
    #         if account_move_company.name == 'Isoterma S.r.l':
                    
    #                 self.line_ids = [(4, line_to_remove.id)]
                
    #                 self.line_ids = [(4, line_to_remove_2.id)]
                                     
    #     for line in self.invoice_line_ids:
    #         account_move_company= self.journal_id.company_id
    #         if account_move_company.name == 'ZIP':
    #             if not line.account_id:
    #                 continue
        
    #             original_account = line.account_id
    #             move_company = self.company_id  # Empresa del move
        
    #             if original_account.company_ids != move_company:
    #                 # Buscar cuenta con el mismo nombre en la empresa del move
    #                 matching_account = self.env['account.account'].search([
    #                     ('name', '=', original_account.name),
    #                     ('company_ids', '=', move_company.id)
    #                 ], limit=1)
        
    #                 if not matching_account:
    #                     # Si no hay una con el mismo nombre, usar cualquier otra de la empresa
    #                     matching_account = self.env['account.account'].search([
    #                         ('company_ids', '=', move_company.id),
    #                         ('deprecated', '=', False),
    #                         ('user_type_id.type', 'not in', ['asset_receivable', 'liability_payable', 'off_balance'])
    #                     ], limit=1)
        
    #                 line.account_id = matching_account

    #     return {
    #         'type': 'ir.actions.client',
    #         'tag': 'reload',
    #     }
                
    # def _fetch_duplicate_reference(self):
    #     # Si hay más de un movimiento contable nuevo (no guardado), evitar la evaluación
    #     if len(self) > 1 or any(move.id is None for move in self):
    #         return {}
    #     return super()._fetch_duplicate_reference()        
