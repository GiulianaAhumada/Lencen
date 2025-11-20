from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging
from datetime import datetime
_logger = logging.getLogger(__name__)

class CustomResPartner(models.Model):
    _inherit = 'res.partner'


    @api.model
   
    def limpiar_alicuotas(self):
        partners = self.search([])
        for partner in partners:
            partner.write({'arba_tax_perception': False, 'arba_tax_retention':False})

    def update_alicuotas(self, tax_perception,tax_retention):
        for record in self:
            record.arba_tax_perception = tax_perception.id
            record.arba_tax_retention = tax_retention.id
            record.write({'arba_tax_perception': tax_perception.id, 'arba_tax_retention':tax_retention.id})

    @api.model
    def create(self, vals):
        new_partner = super(CustomResPartner, self).create(vals)
        cliente_nuevo_cuit = vals.get('vat')
        if cliente_nuevo_cuit:
            self.actualizar_alicuotas()
        
        return new_partner

    def actualizar_alicuotas(self):
        today = datetime.today()
        padron = self.env['arba.padron'].search([
            ('cuit', '=', str(self.vat).replace('-', '')),
            ('fecha_desde', '<=', today),
            ('fecha_hasta', '>=', today)
        ])
        percepcion_aplicar = False
        retencion_aplicar = False
        if not self.vat:
            return

        if not self.l10n_latam_identification_type_id or "CUIT" not in self.l10n_latam_identification_type_id.name:
            return

        # obtengo la empresa padre si existe, sino uso la actual
        current_company = self.env.company
        parent_company = current_company.parent_id if current_company.parent_id else current_company

        if padron:
            tax_perception = self.env["account.tax"].search([
                ('is_perception', '=', True),
                ('type_tax_use', '=', 'sale'),
                ('amount', '=', padron.percepcion),
                ('company_id', '=', parent_company.id)  # Buscar en la empresa padre
            ], limit=1)

            tax_retention = self.env["account.tax"].search([
                ('is_perception', '=', True),
                ('type_tax_use', '=', 'purchase'),
                ('amount', '=', padron.retencion),
                ('company_id', '=', parent_company.id)  # Buscar en la empresa padre
            ], limit=1)

            percepcion_aplicar = tax_perception.id if tax_perception else False
            retencion_aplicar = tax_retention.id if tax_retention else False

        else:
            tax_perception = self.env["account.tax"].search([
                ('is_perception', '=', True),
                ('type_tax_use', '=', 'sale'),
                ('amount', '=', 6),
                ('company_id', '=', parent_company.id)  # Buscar en la empresa padre
            ], limit=1)

            tax_retention = self.env["account.tax"].search([
                ('is_perception', '=', True),
                ('type_tax_use', '=', 'purchase'),
                ('amount', '=', 4.5),
                ('company_id', '=', parent_company.id)  # Buscar en la empresa padre
            ], limit=1)

            percepcion_aplicar = tax_perception.id if tax_perception else False
            retencion_aplicar = tax_retention.id if tax_retention else False

        self.arba_tax_perception = percepcion_aplicar
        self.arba_tax_retention = retencion_aplicar
        
    def actualizar_cliente_nuevo_button_ARBA(self):
        for partner in self:
            if partner.vat:
                partner.actualizar_alicuotas()
            else:
                raise ValidationError("El cliente no tiene CUIT")

            
    #funcion que ejecuto en una accion planificada para que me actualice las alicuotas de todos los partners       
    def actualizar_alicuotas_todos(self):
        today = datetime.today()
        
        partners = self.env['res.partner'].search([
            ('vat', '!=', False),
            ('l10n_latam_identification_type_id.name', 'ilike', 'CUIT')
        ])

        _logger.error(f"Actualizando alícuotas para {len(partners)} partners")

        for partner in partners:
            padron = self.env['arba.padron'].search([
                ('cuit', '=', str(partner.vat).replace('-', '')),
                ('fecha_desde', '<=', today),
                ('fecha_hasta', '>=', today)
            ], limit=1)

            percepcion_aplicar = False
            retencion_aplicar = False

            # obtengo la empresa padre del partner
            current_company = partner.company_id or self.env.company
            parent_company = current_company.parent_id if current_company.parent_id else current_company

            if padron:
                tax_perception = self.env["account.tax"].search([
                    ('is_perception', '=', True),
                    ('type_tax_use', '=', 'sale'),
                    ('amount', '=', padron.percepcion),
                    ('company_id', '=', parent_company.id)
                ], limit=1)

                tax_retention = self.env["account.tax"].search([
                    ('is_perception', '=', True),
                    ('type_tax_use', '=', 'purchase'),
                    ('amount', '=', padron.retencion),
                    ('company_id', '=', parent_company.id)
                ], limit=1)

                percepcion_aplicar = tax_perception.id if tax_perception else False
                retencion_aplicar = tax_retention.id if tax_retention else False
            else:
                tax_perception = self.env["account.tax"].search([
                    ('is_perception', '=', True),
                    ('type_tax_use', '=', 'sale'),
                    ('amount', '=', 6),
                    ('company_id', '=', parent_company.id)
                ], limit=1)

                tax_retention = self.env["account.tax"].search([
                    ('is_perception', '=', True),
                    ('type_tax_use', '=', 'purchase'),
                    ('amount', '=', 4.5),
                    ('company_id', '=', parent_company.id)
                ], limit=1)

                percepcion_aplicar = tax_perception.id if tax_perception else False
                retencion_aplicar = tax_retention.id if tax_retention else False

            # actualizo los impuestos 
            partner.write({
                'arba_tax_perception': percepcion_aplicar,
                'arba_tax_retention': retencion_aplicar
            })

        _logger.error("Actualización de alícuotas completada")


    def actualizar_alicuotas_por_lotes(self):
        today = datetime.today()
        config_param = self.env['ir.config_parameter'].sudo()
        PARAM_NAME = 'arba.last_partner_id'
        LOCK_PARAM = 'arba.batch_running'
        BATCH_SIZE = int(config_param.get_param('arba.batch_size', default="500"))

        # Evitamos ejecuciones simultáneas
        if config_param.get_param(LOCK_PARAM) == '1':
            _logger.warning("Ya hay un proceso en ejecución. Saliendo.")
            return

        try:
            config_param.set_param(LOCK_PARAM, '1')  # Bloqueamos ejecución

            last_partner_id = int(config_param.get_param(PARAM_NAME, default="0"))
            partner_domain = [
                ('id', '>', last_partner_id),
                ('vat', '!=', False),
                ('l10n_latam_identification_type_id.name', 'ilike', 'CUIT')
            ]
            partners = self.env['res.partner'].search(partner_domain, order='id', limit=BATCH_SIZE)

            if not partners:
                _logger.error("No hay más partners para procesar. Proceso finalizado.")
                config_param.set_param(PARAM_NAME, "0")
                return

            _logger.error(f"Procesando lote desde ID {last_partner_id + 1} hasta {partners[-1].id} (Total: {len(partners)})")

            tax_cache = {}
            updated_partners_data = []

            padron_model = self.env['arba.padron'].sudo()
            company_model = self.env['res.company'].sudo()
            tax_model = self.env['account.tax'].sudo()

            all_companies = company_model.search([])

            for partner in partners:
                cuit = str(partner.vat).replace('-', '').strip()
                if not cuit:
                    continue

                padron = padron_model.search([
                    ('cuit', '=', cuit),
                    ('fecha_desde', '<=', today),
                    ('fecha_hasta', '>=', today)
                ], limit=1)

                if not padron:
                    continue

                for company in all_companies:
                    parent_company = company.parent_id or company

                    percepcion_key = (True, 'sale', padron.percepcion, parent_company.id)
                    retencion_key = (True, 'purchase', padron.retencion, parent_company.id)

                    if percepcion_key not in tax_cache:
                        tax = tax_model.search([
                            ('is_perception', '=', True),
                            ('type_tax_use', '=', 'sale'),
                            ('amount', '=', padron.percepcion),
                            ('company_id', '=', parent_company.id)
                        ], limit=1)
                        tax_cache[percepcion_key] = tax.id if tax else False

                    if retencion_key not in tax_cache:
                        tax = tax_model.search([
                            ('is_perception', '=', True),
                            ('type_tax_use', '=', 'purchase'),
                            ('amount', '=', padron.retencion),
                            ('company_id', '=', parent_company.id)
                        ], limit=1)
                        tax_cache[retencion_key] = tax.id if tax else False

                    updated_partners_data.append({
                        'partner_id': partner.id,
                        'company_id': company.id,
                        'percepcion_id': tax_cache[percepcion_key],
                        'retencion_id': tax_cache[retencion_key],
                    })

            for data in updated_partners_data:
                partner = self.env['res.partner'].browse(data['partner_id']).with_company(data['company_id'])
                try:
                    partner.write({
                        'arba_tax_perception': data['percepcion_id'],
                        'arba_tax_retention': data['retencion_id']
                    })
                except Exception as e:
                    _logger.warning(f"Error al actualizar partner {data['partner_id']} en empresa {data['company_id']}: {e}")

            # Guardamos el nuevo last_partner_id y liberamos lock
            config_param.set_param(PARAM_NAME, str(partners[-1].id))
            _logger.error(f"Lote finalizado. Procesados: {len(partners)}. Nuevo last_partner_id: {partners[-1].id}")

        except Exception as e:
            _logger.exception(f"Error al ejecutar actualización de alícuotas por lote: {e}")
            raise
        finally:
            config_param.set_param(LOCK_PARAM, '0')  # Liberamos el bloqueo