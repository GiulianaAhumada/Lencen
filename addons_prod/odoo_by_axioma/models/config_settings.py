from odoo import models, api, fields
import base64
import os
from datetime import datetime
from math import ceil
import logging
from odoo.exceptions import ValidationError, UserError
class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    csv_file = fields.Binary(string='Archivo padrón AGIP')
    data = fields.Text('Detalle', readonly=True)    
    message = fields.Char('Resultado', readonly=True)
    cuits_out = fields.Char('Cuits', readonly=True)
    html_embebido = fields.Html(string='Campo HTML')
    fecha_actual = fields.Date('Fecha Actual', compute='_compute_fecha_actual', store=True)
    
    def actualizar_clientes_forzar_from_settings(self):
        self.ensure_one()
    
        self.env['agip.padron'].actualizar_clientes()
    
        wizard = self.env['agip.mensaje.wizard'].create({
            'mensaje': "Clientes actualizados correctamente.",
        })  
    
        return {
            'name': "Resultado",
            'type': 'ir.actions.act_window',
            'res_model': 'agip.mensaje.wizard',
            'view_mode': 'form',
            'res_id': wizard.id,
            'target': 'new',
        }
        
    @api.depends('csv_file')
    def _compute_fecha_actual(self):
        query = "SELECT fecha_desde FROM agip_padron ORDER BY fecha_desde ASC LIMIT 1"
        self.env.cr.execute(query)
        result = self.env.cr.fetchone()
        if result:
            self.fecha_actual = result[0]  
        
    def process_agip_values(self, agip_values_list):
        agip_model = self.env['agip.padron']
        agip_model.create(agip_values_list)

    def split_and_process_csv(self, lines):
        chunk_size = ceil(len(lines) / 4) 
        for i in range(0, len(lines), chunk_size):
            chunk = lines[i:i + chunk_size]
            self.process_chunk(chunk)

    def process_chunk(self, chunk):
        agip_values_list = []
        for padron in chunk:           
            agip_values_list.append(agip_values)
        self.process_agip_values(agip_values_list)    
    
    @api.onchange('csv_file')
    def test_csv(self):
        self.data = ''
        self.message = ''
        registros_totales = 0
        clientes_actualizados = 0
        if not self.csv_file:
            return
    
        query = "SELECT vat FROM res_partner"
        self.env.cr.execute(query)
        result = self.env.cr.fetchall()
    
        vat_values = [str(record[0]) for record in result if record[0] not in ('', False, None)]
        binary_file = base64.b64decode(self.csv_file)
        text_file = str(binary_file, encoding='utf-8', errors='replace').splitlines()
    
        chunk_size = ceil(len(text_file) / 4) 
        for i in range(0, len(text_file), chunk_size):
            chunk = text_file[i:i + chunk_size]
    
            agip_values_list = []
            for padron in chunk:
                if registros_totales % 10000 == 0:
                    logging.error('Registros procesados: %d', registros_totales)
                padron_fields = padron.split(";")
    
                if len(padron_fields) != 12:
                    self.data += 'Error de formato en registro: ' + padron + '\n'
                    continue
    
                fecha_desde_formatted = datetime.strptime(padron_fields[1], "%d%m%Y").date()
                fecha_hasta_formatted = datetime.strptime(padron_fields[2], "%d%m%Y").date()
                cuit_file = str(padron_fields[3])
                cuit_file_dashed = cuit_file[:2] + '-' + cuit_file[2:-1] + '-' + cuit_file[-1:]
                perception_file = padron_fields[7]
                perception_file_formatted = perception_file.replace(",", ".")
                retention_file = padron_fields[8]
                retention_file_formatted = retention_file.replace(",", ".")
                registros_totales += 1
                duplicate_cuit = False
                for vat in vat_values:
                    
                    agip_values = {
                        'cuit': cuit_file,
                        'cuit_dashed': cuit_file_dashed,
                        'percepcion': perception_file_formatted,
                        'retencion': retention_file_formatted,
                        'fecha_desde': fecha_desde_formatted,
                        'fecha_hasta': fecha_hasta_formatted
                    }
                    clientes_actualizados += 1
                    agip_values_list.append(agip_values)
                    break
            agip_model = self.env['agip.padron']
            agip_model.create(agip_values_list)
            logging.error('terminado con exito')
    
        self.message = 'Archivo procesado correctamente'
        self.data = 'Cuits procesados: ' + str(registros_totales) + '\n' + 'Clientes actualizados: ' + str(clientes_actualizados)
