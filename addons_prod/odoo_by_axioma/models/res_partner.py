from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging
from datetime import datetime
_logger = logging.getLogger(__name__)

class CustomResPartner(models.Model):
    _inherit = 'res.partner'

    sale_tax_perception = fields.Many2one('account.tax', string='Percepción IIBB', context={'active_test': False}, domain = [["active","=",True],["type_tax_use","=","sale"],["is_perception","=",True]])
    sale_tax_retention  = fields.Many2one('account.tax', string='Retención IIBB', context={'active_test': False}, domain = [["active","=",True],["type_tax_use","=","purchase"],["is_perception","=",True]])
    sale_tax_profit = fields.Many2one('tax.rates.retention', string='Régimen ganancias', context={'active_test': False}, domain = [["active","=",True]])

    def limpiar_alicuotas(self):
        partners = self.search([])
        for partner in partners:
            partner.write({'sale_tax_perception': False, 'sale_tax_retention':False})
          

    def update_alicuotas(self, tax_perception,tax_retention):
        _logger.error("proceso partner")
        for record in self:
            record.sale_tax_perception = tax_perception.id
            record.sale_tax_retention = tax_retention.id
            record.write({'sale_tax_perception': tax_perception.id, 'sale_tax_retention':tax_retention.id})
                
    @api.model
    def create(self, vals):
        new_partner = super(CustomResPartner, self).create(vals)
        cliente_nuevo_cuit = vals.get('vat')
        if cliente_nuevo_cuit:
            self.actualizar_alicuotas()
        
        return new_partner

    def actualizar_alicuotas(self):
        today = datetime.today()
        padron = self.env['agip.padron'].search([('cuit', '=', str(self.vat).replace('-','')), ('fecha_desde', '<=', today), ('fecha_hasta', '>=', today)])
        percepcion_aplicar = False
        retencion_aplicar  = False

        if (not self.vat):
            return

        if (not self.l10n_latam_identification_type_id or not "CUIT" in self.l10n_latam_identification_type_id.name):
            return
        
        if (padron):
            tax_perception = self.env["account.tax"].search([('company_id', '=', 2),('is_perception', '=', True),('type_tax_use', '=', 'sale'), ('amount','=',padron.percepcion), ('name','=ilike','%CABA%')])
            tax_retention = self.env["account.tax"].search([('company_id', '=', 2),('is_perception', '=', True),('type_tax_use', '=', 'purchase'), ('amount','=', padron.retencion), ('name','=ilike','%CABA%')])
    
            if(tax_perception):
                percepcion_aplicar = tax_perception.id
            if (tax_retention):
                retencion_aplicar  = tax_retention.id
                
            self.sale_tax_perception = percepcion_aplicar
            self.sale_tax_retention  = retencion_aplicar
        else:
            percepcion_aplicar = self.env["account.tax"].search([('company_id', '=', 2),('is_perception', '=', True),('type_tax_use', '=', 'sale'), ('amount','=',6)])
            retencion_aplicar = self.env["account.tax"].search([('company_id', '=', 2),('is_perception', '=', True),('type_tax_use', '=', 'purchase'), ('amount','=',4.5)])

            self.sale_tax_perception = percepcion_aplicar
            self.sale_tax_retention  = retencion_aplicar
            
        return
        
    def actualizar_cliente_nuevo_button(self):
        for partner in self:
            if partner.vat:
                partner.actualizar_alicuotas()
            else:
                raise ValidationError("El cliente no tiene CUIT")
