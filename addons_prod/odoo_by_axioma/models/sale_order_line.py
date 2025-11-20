from odoo import models, fields, api
import logging
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

class CustomSaleOrderLine(models.Model):
    _inherit = 'sale.order.line'
    
    usd_price = fields.Float('Precio en USD', digits='Precio en USD', default=0.0)
    product_currency = fields.Many2one('res.currency', string='Moneda', context={'active_test': False}, domain=[["active", "=", True]])
    usd_rate = fields.Float('Cotización USD', required=False, digits='Cotización USD',default=0.0)
    product_pricelist = fields.Many2one('product.pricelist', string='Lista de precios')
    authorized_transaction_ids = fields.Char('Resultado', readonly=True)
    delivery_count = fields.Char('Resultado', readonly=True)
    invoice_count = fields.Char('Resultado', readonly=True)
    purchase_order_count = fields.Char('Resultado', readonly=True)
    id_cliente_padre = fields.Char('Resultado', readonly=True)
    id_cliente_hijo = fields.Char('Resultado', readonly=True)
    partner_id = fields.Char('Resultado', readonly=True)
    partner_invoice_id = fields.Char('Resultado', readonly=True)
    partner_shipping_id = fields.Char('Resultado', readonly=True)
    price_unit = fields.Float('Precio Unitario')    

    @api.onchange('product_pricelist')
    def get_product_price(self):
        usd_currency_id = 2

        _logger.error("Product id")
        _logger.error(self.product_id.id)
        _logger.error(self.product_pricelist.id)
        
        #product_line = self.env['product.pricelist.item'].search([('product_id', '=', self.product_id.id),('pricelist_id', '=', self.product_pricelist.id)], limit=1)
        product_line = self.env['product.pricelist.item'].search([('product_tmpl_id', '=', self.product_id.product_tmpl_id.id),('pricelist_id', '=', self.product_pricelist.id)], limit=1)
        
        #product_line = self.env['product.pricelist.item'].search([('pricelist_id', '=', self.product_pricelist.id)], limit=1)

        _logger.error("Product line")
        _logger.error(product_line.product_id)
        _logger.error(product_line.product_tmpl_id)

        
        if product_line:
            if product_line.currency_id.id == usd_currency_id:
                _logger.error("es USD")
                _logger.error(product_line.fixed_price)
                self.usd_price = product_line.fixed_price
            else:
                self.price_unit = product_line.fixed_price
                
            self.product_currency = product_line.currency_id
            self.calc_usd_convertion()

    @api.onchange('usd_price', 'product_currency', 'product_uom_qty','usd_rate','price_unit')
    def calc_usd_convertion(self):
        usd_currency_id = 2
        usd_rate = self.env['res.currency.rate'].search([('currency_id', '=', usd_currency_id)], order='id desc', limit=1)
        
        if usd_rate:
            current_rate = usd_rate.inverse_company_rate
        else:
            current_rate = 0

        for line in self:
            if line.product_currency.id == usd_currency_id:
                line.usd_rate = current_rate
                line.price_unit = (usd_rate.inverse_company_rate or 0.0) * (line.usd_price or 0.0)
            else:
                line.usd_rate = 0
                line.usd_price = 0
                #line.price_unit = 0
    
    @api.onchange('product_id')
    def update_partner_tax(self):
        for line in self:

            account_move_company = line.company_id
            order_customer = line.order_id.partner_id
            name_tax = line.order_id.partner_id.sale_tax_perception.name
            sale_tax = order_customer['sale_tax_perception']
            records = self.env['account.tax'].search([])
            tax_perception = records.filtered(lambda r: r.name == name_tax and r.company_id == account_move_company)
            if sale_tax:
                #limpio los impuestos, agrego la percepcion correspondiente y el iva del producto
                line.tax_id = [(6, 0, [])]
                for taxes in line.product_id.taxes_id:
                    line.tax_id = [(4, taxes.id)]
                line.tax_id = [(4, tax_perception.id)]
            else:
                #limpio los impuestos, agrego el iva del producto
                line.tax_id = [(6, 0, [])]
                for taxes in line.product_id.taxes_id:
                    line.tax_id = [(4, taxes.id)]
                




    

            

    