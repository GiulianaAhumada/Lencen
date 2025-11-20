from odoo import models, fields

class ResCompany(models.Model):
    _inherit = 'res.company'

    tributa = fields.Boolean(string="¿Tributa?" , default="True") 
    nombre_a_mostrar = fields.Char(string="Nombre de empresa a mostrar") 
    numero_remito = fields.Integer(string='Numero de remito', default=0)
    es_agente_retencion = fields.Boolean(
        string='Es agente de retención',
        help='Indica si la empresa es agente de retención'
    )
    es_informal = fields.Boolean(
        string='Es informal',
        help='Indica si el contactola empresa tiene facturación informal'
    )