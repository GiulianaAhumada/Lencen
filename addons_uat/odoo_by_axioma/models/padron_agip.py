from odoo import models, api, fields, tools
import csv
import base64
import io
from odoo.exceptions import ValidationError,UserError
import logging
from datetime import date, timedelta

_logger = logging.getLogger(__name__)

class Agip(models.Model):
    _name = 'agip.padron'
    _description = 'Padron de Agip'

    cuit = fields.Char('CUIT', readonly=True)
    cuit_dashed = fields.Char('CUIT dashed', readonly=True)
    percepcion = fields.Float('Percepcion', readonly=True)
    retencion = fields.Float('Retencion', readonly=True)
    fecha_desde = fields.Date(string="Fecha desde")
    fecha_hasta = fields.Date(string="Fecha hasta")
    partner_updated = fields.Boolean('Partner Updated', readonly=True)
    data = fields.Text('Detalle', readonly=True)
    message = fields.Char('Resultado', readonly=True)
    razon_social = fields.Char(string="Razón Social", compute="_compute_razon_social",  store=True)

    @api.model
    def actualizar_clientes(self):
        partners = self.env['res.partner'].search([('vat', '!=', False)])
        total = 0
    
        # Armar una lista de CUITs limpios y dash
        vat_clean_list = [p.vat.replace("-", "") for p in partners if p.vat]
        vat_dashed_list = [p.vat for p in partners if p.vat]
    
        # Traer los registros del padrón que coincidan con alguno de los CUITs
        agip_records = self.env['agip.padron'].search([
            '|',
            ('cuit', 'in', vat_clean_list),
            ('cuit_dashed', 'in', vat_dashed_list)
        ], order='fecha_desde desc')
    
        # Agrupar por CUIT (el más reciente por cuit)
        agip_map = {}
        for record in agip_records:
            key = record.cuit or record.cuit_dashed
            if key not in agip_map:
                agip_map[key] = record
    
        for partner in partners:
            vat_clean = partner.vat.replace("-", "")
            agip_record = agip_map.get(vat_clean) or agip_map.get(partner.vat)
    
            if agip_record:
                total += 1
                percepcion = agip_record.percepcion
                retencion = agip_record.retencion
    
                # Percepción
                if percepcion == 0.00:
                    partner.sale_tax_perception = False
                else:
                    tax_perception = self.env["account.tax"].search([
                        ("is_perception", "=", True),
                        ("amount", "=", percepcion),
                        ("type_tax_use", "=", "sale")
                    ], limit=1)
                    if tax_perception:
                        partner.sale_tax_perception = tax_perception.id
    
                # Retención
                if retencion == 0.00:
                    partner.sale_tax_retention = False
                else:
                    tax_retention = self.env["account.tax"].search([
                        ("is_perception", "=", True),
                        ("amount", "=", retencion),
                        ("type_tax_use", "=", "purchase")
                    ], limit=1)
                    if tax_retention:
                        partner.sale_tax_retention = tax_retention.id
    
        _logger.error("Total partners actualizados: %s" % total)

    

    
            
    
    @api.model
    def actualizar_cliente_nuevo(self, cliente_nuevo_cuit):            
        if cliente_nuevo_cuit:
            client = self.env['res.partner'].search([('vat', 'in', [cliente_nuevo_cuit])], limit=1)
            total = 0
            if client:            
                
                cliente_nuevo_cuit = cliente_nuevo_cuit.replace("-", "")
                agip_record = self.env['agip.padron'].search([('cuit', '=', cliente_nuevo_cuit)], limit=1)            
               
                if agip_record:
                    total += 1
                    percepcion = agip_record.percepcion
                    retencion = agip_record.retencion
        
                    if percepcion == 0.00:
                        client.update({'sale_tax_perception': False})
                        
                    if retencion == 0.00:
                        client.update({'sale_tax_retention': False})
                        
                    tax_perception = self.env["account.tax"].search([
                        ("is_perception", "=", True),
                        ("amount", "=", percepcion),
                        ("type_tax_use", "=", "sale")], limit=1)
                    tax_retention = self.env["account.tax"].search([
                        ("is_perception", "=", True),
                        ("amount", "=", retencion),
                        ("type_tax_use", "=", "purchase")], limit=1)
                    
                    if not tax_perception and percepcion !=0:                                     
                        agip_record.message = 'ERROR'
                        agip_record.data = 'ERROR: Percepción no encontrada para importe: ' + str(percepcion) + '%' + '\n' + 'Por favor crear Impuesto de Percepción para ese monto' + '\n'
                        _logger.error(agip_record.data)                
                    
                    if not tax_retention and retencion !=0:
                        agip_record.message = 'ERROR'
                        agip_record.data = 'ERROR: Retención no encontrada para importe: ' + str(retencion) + '%' + '\n' + 'Por favor crear Impuesto de Retención para ese monto' + '\n'
                        _logger.error(agip_record.data)
                
                    client.update({'sale_tax_perception': tax_perception.id, 'sale_tax_retention': tax_retention.id})                
                    _logger.error("Total contactos procesados: %s" % total)
                #else:
                    #raise ValidationError("El CUIT no se encuentra en el padron")
       
    @api.model
    def eliminar_registros_padron(self):
        records = self.env['agip.padron'].search([])
        records.unlink()

       