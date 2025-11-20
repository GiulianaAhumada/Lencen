from odoo import models, fields, api
import logging
from odoo.exceptions import ValidationError
_logger = logging.getLogger(__name__)

class CustomSaleOrder(models.Model):
    _inherit = 'sale.order'
    

    @api.onchange('company_id')
    def update_partner_tax(self):
        for line in self.order_line:
    
            order_customer = line.order_partner_id
            sale_tax = order_customer['sale_tax_perception']
            if(sale_tax):
                line.tax_id = [(4, sale_tax.id)]
    
    @api.onchange('partner_id')
    def actualizar_alicuota_partner(self):
        #Actualizo la alicuota del partner en base a lo cargado en el padron
        for line in self:
            line.partner_id.actualizar_alicuotas()

            
        for a in line.order_line:
                a.update_partner_tax()

                        