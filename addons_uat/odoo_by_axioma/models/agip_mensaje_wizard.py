from odoo import models, fields

class AgipMensajeWizard(models.TransientModel):
    _name = 'agip.mensaje.wizard'
    _description = 'Mensaje de Éxito para actualización de clientes'

    mensaje = fields.Text(string="Mensaje", readonly=True)

    def action_aceptar(self):
        return {'type': 'ir.actions.client', 'tag': 'reload'}
