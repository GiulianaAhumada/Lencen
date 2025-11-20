from odoo import models, fields, api, _
from odoo.exceptions import UserError

import logging

_logger = logging.getLogger(__name__)

class StockLot(models.Model):
    _inherit = 'stock.lot'
    
    name = fields.Char(
        string="Número de lote",
        required=True,
        index=True
    )
    numero_lote = fields.Char(string='Número de lote', readonly=True) #no se utiliza más

    numero_serie_unidad = fields.Char(
        string='Número de serie por unidad',
        readonly=True
        )
        
    numero_serie_lecen = fields.Char(
        string="Número de serie Lecen",
        compute="_compute_numero_serie_lecen",
        store=True
    )


    qty_available = fields.Float(
        string="Cantidad disponible",
        compute="_compute_qty_available",
        store=False
    )

    ubicacion_interna = fields.Char(
        string="Ubicación Interna"
    )

    @api.depends('product_id')
    def _compute_qty_available(self):
        for lot in self:
            if lot.product_id:

                lot.qty_available = lot.product_id.qty_available
            
    @api.depends('name', 'numero_serie_unidad')
    def _compute_numero_serie_lecen(self):
        for lot in self:
            if lot.name and lot.numero_serie_unidad:
                lot.numero_serie_lecen = f"{lot.name}{lot.numero_serie_unidad}"
            else:
                lot.numero_serie_lecen = lot.name or lot.numero_serie_unidad or ""

    def action_open_label_layout(self):
        view = self.env.ref('odoo_by_axioma.lot_label_layout_form')
        return {
            'name': _('Elegir Formato de Etiquetas'),
            'type': 'ir.actions.act_window',
            'res_model': 'lot.label.layout',
            'views': [(view.id, 'form')],
            'target': 'new',
            'context': {
                'default_lot_ids': [(6, 0, self.ids)], 
            }

        }



class LotLabelLayout(models.TransientModel):
    _name = 'lot.label.layout'
    _description = 'Elegir formato y cantidad de etiquetas de lotes'

    print_format_2= fields.Selection([
        ('small', 'Etiqueta Pequeña'),
        ('large', 'Etiqueta Grande'),
    ], string="Formato", default='small', required=True)

    custom_quantity = fields.Integer('Cantidad de copias', default=1, required=True)
    lot_ids = fields.Many2many(
        'stock.lot',
        string="Lotes",
        default=lambda self: [(6, 0, self._context.get('default_lot_ids', []))],
        store=True
    )
    

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        _logger.error("LOT IDS default_get: %s", res.get('lot_ids'))
        return res
    def process(self):
        self.ensure_one()

        # Debug: mostrar IDs de lotes en el wizard
        _logger.error("LOT IDS EN EL WIZARD: %s", self.lot_ids.ids)

        # Validaciones
        if self.custom_quantity <= 0:
            raise UserError(_('La cantidad debe ser positiva.'))
        if not self.lot_ids:
            raise UserError(_("No hay lotes seleccionados para imprimir etiquetas."))

        # Elegir el reporte según el formato
        if self.print_format_2 == 'small':
            xml_id = 'odoo_by_axioma.report_lot_label_small_action'
        else:
            xml_id = 'odoo_by_axioma.report_lot_label_large_action'

        report = self.env.ref(xml_id)

        # Pasar el recordset completo al reporte y datos extra
        report_action = report.report_action(self.lot_ids, data={
            'quantity_by_lot': {lot.id: self.custom_quantity for lot in self.lot_ids},
        })


        # Cerrar wizard después de descargar el PDF
        report_action.update({'close_on_report_download': True})

        return report_action



# --- Reportes Abstract Models ---
class ReportLotLabelSmall(models.AbstractModel):
    _name = 'report.odoo_by_axioma.report_lot_label_small'
    _description = 'Reporte etiquetas de lotes pequeñas'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.lot'].browse(docids)
        return {
            'docs': docs,
            'data': data or {},
            'debug_msg': "Entró reporte chico con %s lotes" % len(docs),
        }


class ReportLotLabelLarge(models.AbstractModel):
    _name = 'report.odoo_by_axioma.report_lot_label_large'
    _description = 'Reporte etiquetas de lotes grandes'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.lot'].browse(docids)
        return {
            'docs': docs,
            'data': data or {},
            'debug_msg': "Entró al reporte grande con %s lotes" % len(docs),
        }
