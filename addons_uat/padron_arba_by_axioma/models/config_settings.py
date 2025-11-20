from odoo import models, api, fields, _
import base64
import os
from datetime import datetime
from math import ceil
import logging
import threading
from odoo.exceptions import ValidationError
import time
from collections import defaultdict
import logging
_logger = logging.getLogger(__name__)

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    csv_file = fields.Binary(string='Archivo padrón')
    csv_file_percepciones = fields.Binary(string='Archivo de Percepciones')
    csv_file_retenciones = fields.Binary(string='Archivo de Retenciones')
    data = fields.Text('Detalle', readonly=True)    
    message = fields.Char('Resultado', readonly=True, store=True)
    cuits_out = fields.Char('Cuits', readonly=True)
    html_embebido = fields.Html(string='Campo HTML')
    fecha_actual = fields.Char('Fecha Actual', compute='_compute_fecha_actual', store=True)
    cantidadOK = fields.Integer('Cantidad procesados', default=0, store=True)
    cantidad_vista = fields.Char('Cantidad cont procesados: ', store=False)



    
    
    def cargar_alicuotas_desde_archivo(self):
        registros_totales = 0
        base_path = "/odoo/custom/addons_prod/padron_arba_by_axioma/percepciones/"
        file_prefix = "perc_part_"
        
        try:
            file_names = sorted([
                f for f in os.listdir(base_path)
                if f.startswith(file_prefix) and f.endswith(".txt")
            ])
        except FileNotFoundError:
            _logger.error(f"No se encontró el directorio: {base_path}")
            self.message = f"Error: No se encontró el directorio {base_path}"
            return

        if not file_names:
            self.message = f"No se encontraron archivos con prefijo {file_prefix}"
            return

        arba_model = self.env['arba.padron']
        total_nuevos = 0
        total_actualizados = 0

        for file_name in file_names:
            file_path = os.path.join(base_path, file_name)
            _logger.error(f"Procesando archivo: {file_path}")

            if not os.path.exists(file_path):
                _logger.warning(f"Archivo no encontrado: {file_path}")
                continue

            cuit_records = defaultdict(lambda: {
                'cuit': '',
                'percepcion': None,
                'retencion': None,
                'fecha_desde': None,
                'fecha_hasta': None
            })

            with open(file_path, "rb") as file:
                binary_data = base64.b64encode(file.read())
                registros_totales += self.process_file(binary_data, True, cuit_records) #MUY IMPORTANTE True=Percepcion False=Retencion

            arba_values_list = list(cuit_records.values())
            cuits = [v['cuit'] for v in arba_values_list if v['cuit']]

            existing_records = {
                rec['cuit']: rec for rec in arba_model.search_read(
                    [('cuit', 'in', cuits)],
                    ['id', 'cuit', 'percepcion', 'retencion', 'fecha_desde', 'fecha_hasta']
                )
            }

            nuevos_registros = []
            to_update = []

            for values in arba_values_list:
                if not values['cuit']:
                    _logger.error(f"Registro sin CUIT válido: {values}")
                    continue

                if values['cuit'] in existing_records:
                    existing_record = existing_records[values['cuit']]
                    update_data = {}

                    if values['percepcion'] is not None and existing_record['percepcion'] != float(values['percepcion']):
                        update_data['percepcion'] = float(values['percepcion'])

                    if values['retencion'] is not None and existing_record['retencion'] != float(values['retencion']):
                        update_data['retencion'] = float(values['retencion'])

                    if values['fecha_desde'] and (not existing_record['fecha_desde'] or values['fecha_desde'] < existing_record['fecha_desde']):
                        update_data['fecha_desde'] = values['fecha_desde']

                    if values['fecha_hasta'] and (not existing_record['fecha_hasta'] or values['fecha_hasta'] > existing_record['fecha_hasta']):
                        update_data['fecha_hasta'] = values['fecha_hasta']

                    if update_data:
                        to_update.append((existing_record['id'], update_data))
                else:
                    nuevos_registros.append(values)

            if nuevos_registros:
                arba_model.create(nuevos_registros)
                total_nuevos += len(nuevos_registros)

            for record_id, data in to_update:
                arba_model.browse(record_id).write(data)
            total_actualizados += len(to_update)

            # Hacer commit tras cada archivo para liberar memoria y evitar timeout
            self.env.cr.commit()
            _logger.error(f"Archivo {file_name} procesado con éxito. Nuevos: {len(nuevos_registros)}, Actualizados: {len(to_update)}")

        self.message = f"Padrón ARBA procesado.\nTotal archivos: {len(file_names)}\nRegistros procesados: {registros_totales}\nNuevos: {total_nuevos}\nActualizados: {total_actualizados}"
        _logger.error(self.message)

    
    def actualizar_clientes_forzar_from_settings(self):
        arba_padron_model = self.env['arba.padron']
        cantidadPartners = self.env['res.partner'].search_count([('l10n_latam_identification_type_id.name', '=', 'CUIT' )])
        tamanoPagina = 1500
        offset = 0
  
        cantidadPaginas = cantidadPartners // tamanoPagina
        resto = cantidadPartners % tamanoPagina

        resultadoThread = []
        #debug
        #cantidadPaginas = 4 
        logging.warning("threads a usar {}".format(cantidadPaginas))
        threads = []
        for i in range(cantidadPaginas):
            thread = threading.Thread(target=self._process_order, args=(arba_padron_model,offset,tamanoPagina,resultadoThread))
            threads.append(thread)
            offset += tamanoPagina
            #self.cantidadOK += tamanoPagina
        
        if(resto > 0):
            tamanoPagina = resto
            thread = threading.Thread(target=self._process_order, args=(arba_padron_model,offset,tamanoPagina,resultadoThread))
            threads.append(thread)
            #self.cantidadOK += tamanoPagina
            
        #self._process_order(arba_padron_model,10,80)
            
        for t in threads:
            t.start()
            
        for t in threads:
            t.join()

        cantidadOK = sum(1 for e in resultadoThread if e['result'] == 'OK')
        registrosConError = list(filter(lambda e: e['result'] != 'OK', resultadoThread))
        detalleErrores = "No hubo errores" if len(registrosConError) == 0 else registrosConError
        #raise ValidationError(_("Se procesaron: {}".format(len(resultadoThread))))
        
        #Obtengo los mensajes almacenados por los threads y valido si fue una ejecucion exitosa
        #huboError = self.env['ir.config_parameter'].get_param('ultimo_error_carga_arba')
        #if(huboError):
        #    raise ValidationError(_("Ocurrió un error en el proceso: {}".format(huboError)))
            
        self.env['ir.config_parameter'].set_param('fecha_arba_procesados',str(datetime.now().strftime("%c")))
        self.env.cr.commit()
        #raise ValidationError(_("Se procesaron {} registros.\n Registros con error: {}".format(cantidadOK,detalleErrores)))


    @api.depends('csv_file')
    def _compute_fecha_actual(self):
        fechaUltimaActualizacion = self.env['ir.config_parameter'].get_param('fecha_arba_procesados')
        if not fechaUltimaActualizacion:
            raise ValidationError('No está configurado el parámetro fecha_arba_procesados')
        else:
            for record in self:
                record.fecha_actual = fechaUltimaActualizacion 
        
    def process_arba_values(self, arba_values_list):
        arba_model = self.env['arba.padron']
        arba_model.create(arba_values_list)

    def split_and_process_csv(self, lines):
        chunk_size = ceil(len(lines) / 4) 
        for i in range(0, len(lines), chunk_size):
            chunk = lines[i:i + chunk_size]
            self.process_chunk(chunk)

    def process_chunk(self, chunk):
        arba_values_list = []
        for padron in chunk:           
            arba_values_list.append(arba_values)
        self.process_arba_values(arba_values_list)    
    
    @api.onchange('csv_file_percepciones', 'csv_file_retenciones')
    def process_csv_files(self):
        self.data = ''
        self.message = ''
        registros_totales = 0
        clientes_actualizados = 0

        if not self.csv_file_percepciones and not self.csv_file_retenciones:
            return

        cuit_records = defaultdict(lambda: {
            'cuit': '',
            'cuit_dashed': '',
            'percepcion': None,
            'retencion': None,
            'fecha_desde': None,
            'fecha_hasta': None
        })

        if self.csv_file_percepciones:
            registros_totales += self.process_file(self.csv_file_percepciones, True, cuit_records)

        if self.csv_file_retenciones:
            registros_totales += self.process_file(self.csv_file_retenciones, False, cuit_records)

        arba_model = self.env['arba.padron']
        arba_values_list = list(cuit_records.values())

        for values in arba_values_list:
            existing_record = arba_model.search([('cuit', '=', values['cuit'])], limit=1)
            
            if existing_record:
                # si ya existe, actualizar percepcion y retencion si tienen valores nuevos
                if values['percepcion'] is not None:
                    existing_record.percepcion = values['percepcion']
                if values['retencion'] is not None:
                    existing_record.retencion = values['retencion']
                
                # actualizar fechas si corresponde
                existing_record.fecha_desde = max(existing_record.fecha_desde, values['fecha_desde'])
                existing_record.fecha_hasta = max(existing_record.fecha_hasta, values['fecha_hasta'])
                
            
            else:
                # si no existe crear un nuevo registro
                arba_model.create(values)

        clientes_actualizados = len(arba_values_list)

        self.message = 'Archivos procesados correctamente'
        self.data = f'Registros procesados: {registros_totales}\nClientes actualizados: {clientes_actualizados}'

    def process_file(self, binary_data, is_percepcion, cuit_records):
        registros_procesados = 0
        text_file = str(base64.b64decode(binary_data), encoding='utf-8', errors='replace').splitlines()

        for line in text_file:
            padron_fields = line.split(";")
            if len(padron_fields) != 11:
                self.data += f'Error de formato en línea: {line}\n'
                continue

            cuit = padron_fields[4]
            fecha_desde = datetime.strptime(padron_fields[2], "%d%m%Y").date()
            fecha_hasta = datetime.strptime(padron_fields[3], "%d%m%Y").date()

            valor_str = padron_fields[8].strip().replace(",", ".")  # Limpia espacios y cambia coma por punto

            try:
                valor = float(valor_str)
            except ValueError:
                _logger.error(f"Error al convertir {valor_str} a float en línea: {line}")
                valor = None  # Si el valor no es numérico, lo ignoramos

            key = cuit  

            if key not in cuit_records:
                cuit_records[key] = {
                    'cuit': cuit,
                    'cuit_dashed': f"{cuit[:2]}-{cuit[2:-1]}-{cuit[-1:]}",
                    'percepcion': None,
                    'retencion': None,
                    'fecha_desde': fecha_desde,
                    'fecha_hasta': fecha_hasta
                }

            # Solo asignar valores si son numéricos
            if valor is not None:
                if is_percepcion:
                    cuit_records[key]['percepcion'] = valor
                else:
                    cuit_records[key]['retencion'] = valor

            # Ajustar fechas para mantener la más antigua y la más reciente
            cuit_records[key]['fecha_desde'] = min(cuit_records[key]['fecha_desde'], fecha_desde)
            cuit_records[key]['fecha_hasta'] = max(cuit_records[key]['fecha_hasta'], fecha_hasta)

            registros_procesados += 1

        return registros_procesados