from odoo import models, fields, api
from odoo.exceptions import ValidationError
import logging
from odoo.exceptions import ValidationError
_logger = logging.getLogger(__name__)

class CustomStockPicking(models.Model):
    _inherit = "stock.picking"

    num_remito_proveedor = fields.Char('Numero remito proveedor: ')
    fecha_remito_proveedor = fields.Char('Fecha remito proveedor: ')
    company_remito = fields.Many2one('res.company', 'Compañía del remito',default=lambda s: s.env.company.id, index=True)
    #numero_remito = fields.Integer(string='Numero de remito', compute='_compute_numero_remito', default=0)
    numero_remito = fields.Integer(string='Numero de remito', default=0)
    orden_de_compra = fields.Char('Orden de compra', compute='get_order')
    company_sale_order = fields.Many2one('res.company', 'Compañía del remito',compute='get_company_sale')
    numero_remito_char = fields.Char('numero remito char')
    numero_remito_whit_zero = fields.Char('Numero de remito a imprimir', compute='obtener_numero_remito', readonly=True)
    
    fecha_remito = fields.Date(string='Fecha de remito')
    @api.depends('origin')           
    def get_order(self):
        for line in self:
            line.orden_de_compra = ''
            sale_order = self.env['sale.order'].search([('name', '=', line.origin)], limit=1)
            if sale_order and sale_order.orden_de_compra:
                line.orden_de_compra = sale_order.orden_de_compra
        
    @api.onchange('company_remito')
    def _onchange_company_remito(self):
        _logger.info('SET ONCHANGE COMPANY')
        #self.numero_remito = self.company_remito.numero_remito

    @api.model
    def obtener_numero_remito(self):
        prefijo = '00014'
            
        for line in self:
            if (not line.company_remito or 'Isoterma' not in line.company_remito.name):
                prefijo = '00000'
            if (not line.numero_remito > 0):
                line.numero_remito_whit_zero = '0000000000000'
            elif(line.numero_remito):
                line.numero_remito_char = str(line.numero_remito)
                line.numero_remito_whit_zero = prefijo + line.numero_remito_char.zfill(8)
            else:
                line.numero_remito_whit_zero = '0000000000000'
                
            
            

    def generate_next_remito(self):
        for line in self:
            #picking_type = self.env['stock.picking.type'].search([('id','=',line.picking_type_id)])
            #if (picking_type.code != 'outgoing'):
                #return
                #vals['numero_remito'] = 0
                #newStockPicking = super(CustomStockPicking, self).create(vals)
                #return newStockPicking
                
            related_company = self.env.company
            if line.origin != False:
                _logger.info('ORIGIN')
                presupuesto_asociado = self.env['sale.order'].search([('name','=', line.origin)])
                if (presupuesto_asociado):
                    _logger.info('PRES')
                    _logger.info(presupuesto_asociado.company_fact)
                    line.company_remito = presupuesto_asociado.company_fact.id
                    related_company = presupuesto_asociado.company_fact
                
            _logger.info('SET ORIGIN')
            
            related_company.numero_remito += 1
            line.numero_remito = related_company.numero_remito

        self.obtener_numero_remito();
        
        #newStockPicking = super(CustomStockPicking, self).create(vals)
        #return newStockPicking
    
    #@api.model
    #def create(self, vals):
    ##Unicamente genero nro de remito si es una entrega
        #picking_type = self.env['stock.picking.type'].search([('id','=',vals['picking_type_id'])])
        #if (picking_type.code != 'outgoing'):
        #    vals['numero_remito'] = 0
        #    newStockPicking = super(CustomStockPicking, self).create(vals)
        #    return newStockPicking
            
        #related_company = self.env.company
        #if 'origin' in vals:
         #   _logger.info('ORIGIN')
         #   presupuesto_asociado = self.env['sale.order'].search([('name','=', vals['origin'])])
         #   if (presupuesto_asociado):
         #       _logger.info('PRES')
         #       _logger.info(presupuesto_asociado.company_fact)
         #       vals['company_remito'] = presupuesto_asociado.company_fact.id
         #       related_company = presupuesto_asociado.company_fact
            
        #_logger.info('SET ORIGIN')
        
        #related_company.numero_remito += 1
        #vals['numero_remito'] = related_company.numero_remito

        #self.obtener_numero_remito();
        
        #newStockPicking = super(CustomStockPicking, self).create(vals)
        #return newStockPicking
            
        
    @api.depends('origin','company_remito')           
    def get_order(self):
        for line in self:
            line.orden_de_compra = ''
            sale_order = self.env['sale.order'].search([('name', '=', line.origin)], limit=1)
            if sale_order and sale_order.orden_de_compra:
                line.orden_de_compra = sale_order.orden_de_compra


    @api.depends('origin')           
    def get_company_sale(self):
        for line in self:
            sale_order = self.env['sale.order'].search([('name', '=', line.origin)], limit=1)
            line.company_sale_order=sale_order.company_fact
