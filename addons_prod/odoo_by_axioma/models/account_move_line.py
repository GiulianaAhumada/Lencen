from odoo import models, fields, api
import logging
from contextlib import contextmanager
from odoo.exceptions import ValidationError
_logger = logging.getLogger(__name__)

class CustomMoveLine(models.Model):
    _inherit = 'account.move.line'
    
    

    # @api.ondelete(at_uninstall=False)
    # def _prevent_automatic_line_deletion(self):
    #     _logger.error("asd")
       
    
        
    @api.onchange('product_id')
    def update_partner_tax(self):
        for line in self:
            company = line.company_id
            move = line.move_id
            move_type = move.move_type
            doc_type = move.l10n_latam_document_type_id.id

            # Si la compañía NO tributa
            if not company.tributa:
                # Buscamos una sola vez los impuestos de la compañía
                taxes = self.env['account.tax'].search([('company_id', '=', company.id)])
                iva_ventas = taxes.filtered(lambda t: t.name == 'IVA 0%' and t.type_tax_use == 'sale')
                iva_compras = taxes.filtered(lambda t: t.name == 'IVA 0%' and t.type_tax_use == 'purchase')
                iva_doc_tipo_C = taxes.filtered(lambda t: t.name == 'IVA No Corresponde' and t.type_tax_use == 'purchase')

                if move_type in ('out_invoice', 'out_refund'):
                    line.tax_ids = [(6, 0, iva_ventas.ids)]
                elif move_type in ('in_invoice', 'in_refund'):
                    if doc_type == 11:
                        line.tax_ids = [(6, 0, iva_doc_tipo_C.ids)]
                    else:
                        line.tax_ids = [(6, 0, iva_compras.ids)]

            # Si la compañía SÍ tributa
            else:
                if move_type in ('out_invoice', 'out_refund'):
                    invoice_origin = move.invoice_origin
                    sale_order = self.env['sale.order'].search([('name', '=', invoice_origin)], limit=1)

                    customer = line.partner_id
                    sale_tax = customer.sale_tax_perception

                    if sale_tax:
                        # Agregamos impuestos del producto + percepción
                        tax_ids = line.product_id.taxes_id.ids + [sale_tax.id]
                        line.tax_ids = [(6, 0, tax_ids)]

                    

    # @api.onchange('uom_id')
    # def _onchange_uom_id(self):
    #     if self.display_type in ('line_section', 'line_note'):
    #         return
    #     taxes = self._get_computed_taxes()
    #     if taxes and self.move_id.fiscal_position_id:
    #         taxes = self.move_id.fiscal_position_id.map_tax(taxes)
    #     self.tax_ids = taxes
