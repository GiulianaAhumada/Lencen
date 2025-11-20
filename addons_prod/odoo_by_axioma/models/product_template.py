from odoo import models, fields, api
import uuid

class ProductTemplate(models.Model):
    _inherit = "product.template"

    barcode = fields.Char("Código de barras", copy=False)

    @api.model
    def create(self, vals):
        if not vals.get("barcode"):
            # Generar un código único, por ejemplo con UUID
            vals["barcode"] = str(uuid.uuid4().int)[:13]  # 13 dígitos estilo EAN-13
        return super().create(vals)


class ProductProduct(models.Model):
    _inherit = "product.product"

    barcode = fields.Char("Código de barras", copy=False)

    @api.model
    def create(self, vals):
        if not vals.get("barcode"):
            vals["barcode"] = str(uuid.uuid4().int)[:13]
        return super().create(vals)