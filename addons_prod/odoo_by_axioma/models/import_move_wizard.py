from odoo import models, fields, api, _
import base64
import io
import csv
import json
from datetime import datetime
from openpyxl import load_workbook
from odoo.exceptions import UserError
import logging
_logger = logging.getLogger(__name__)

class ImportMoveWizard(models.TransientModel):
    _name = 'import.move.wizard'
    _description = 'Importar Asientos Contables'

    file = fields.Binary(string="Archivo", required=True)
    file_name = fields.Char(string="Nombre del archivo")

    def _parse_file(self):
        binary_data = base64.b64decode(self.file)
        stream = io.BytesIO(binary_data)

        if self.file_name.endswith('.csv'):
            return self._parse_csv(stream)
        elif self.file_name.endswith('.xlsx'):
            return self._parse_xlsx(stream)
        else:
            raise UserError(_('Formato no soportado.'))

    def _parse_csv(self, stream):
        # Intentar leer con distintos delimitadores comunes
        text = stream.read().decode('utf-8')
        delimiters = [',', ';', '\t']

        for delimiter in delimiters:
            stream_io = io.StringIO(text)
            reader = csv.DictReader(stream_io, delimiter=delimiter)
            headers = reader.fieldnames
            # Verificamos que exista el encabezado esperado 'CUIT'
            if headers and 'CUIT' in headers:
                # Si está bien, procesamos
                return self._prepare_lines(list(reader))
        # Si no encontró encabezado correcto, lanzamos error
        raise UserError(_("No se encontró el encabezado 'CUIT' en el archivo CSV o delimitador incorrecto."))


    def _parse_xlsx(self, stream):
        workbook = load_workbook(stream, data_only=True)
        sheet = workbook.active
        headers = [cell.value for cell in sheet[1]]
        lines = []
        for row in sheet.iter_rows(min_row=2, values_only=True):
            values = dict(zip(headers, row))
            lines.append(values)
        return self._prepare_lines(lines)

    def _prepare_lines(self, rows):
        result = []
        cuits_sin_importe = []   # << NUEVA lista
        partner_generico = self.env['res.partner'].search([('name', '=', 'Contacto genérico')], limit=1)
        if not partner_generico:
            raise UserError(_("No se encontró el contacto genérico. Crear uno con el nombre exacto: 'Contacto genérico'"))

        for row in rows:
            # Ignorar filas vacías: todas las columnas None o CUIT None
            if not row or all(value is None for value in row.values()) or not row.get('CUIT'):
                _logger.warning("Fila ignorada por vacía o CUIT vacío: %s", row)
                continue
            try:
                cuit = str(row.get('CUIT') or '').strip()
                if not cuit:
                    raise UserError(_('Falta el CUIT en una línea.'))

                fecha = row.get('Fecha')
                if isinstance(fecha, str):
                    fecha = datetime.strptime(fecha, '%Y-%m-%d').date()

                importe_raw = row.get('Importe')
                if importe_raw is None or str(importe_raw).strip() == '':
                    cuits_sin_importe.append(cuit)   # << Guardamos el CUIT y seguimos
                    continue
                importe = float(str(importe_raw).replace(',', '.'))

                ref = str(row.get('Referencia', ''))
                
                concepto = str(row.get('Concepto', '') or '').strip()

                partner = self.env['res.partner'].search([('vat', '=', cuit)], limit=1)
                if partner:
                    linked_partner = partner.ref_adm_id if partner.ref_adm_id else partner_generico
                else:
                    linked_partner = partner_generico

                result.append({
                    'cuit': cuit,
                    'date': fecha,
                    'amount_total': importe,
                    'ref': ref,
                    'concepto': concepto,
                    'partner_id': linked_partner.id,
                    'generico': linked_partner == partner_generico,
                })
            except Exception as e:
                raise UserError(_('Error procesando línea: %s') % str(e))
            
        return result, cuits_sin_importe


    def _split_duplicates(self, parsed_lines):
        duplicates = []
        valid = []

        for line in parsed_lines:
            if not line['partner_id']:
                continue

            domain = [
                ('partner_id', '=', line['partner_id']),
                ('date', '=', line['date']),
                ('move_id.state', '!=', 'cancel'),
                ('debit', '=', line['amount_total']),
            ]
            exists = self.env['account.move.line'].search_count(domain) > 0

            if exists:
                duplicates.append(line)
            else:
                valid.append(line)

        return valid, duplicates

    def action_import(self):
        lines, cuits_sin_importe = self._parse_file()   # << Ahora devuelve 2 cosas
        valid, duplicates = self._split_duplicates(lines)

        # Detectar líneas con contacto genérico
        cuit_no_encontrados = sorted(set(line['cuit'] for line in lines if line.get('generico')))

        def convert_dates_to_str(list_of_dicts):
            for record in list_of_dicts:
                if 'date' in record and hasattr(record['date'], 'isoformat'):
                    record['date'] = record['date'].isoformat()
            return list_of_dicts

        valid = convert_dates_to_str(valid)
        duplicates = convert_dates_to_str(duplicates)

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'import.move.confirmation.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_non_duplicates_json': json.dumps(valid),
                'default_duplicates_json': json.dumps(duplicates),
                'default_created_count': 0,
                'default_duplicate_count': len(duplicates),
                'default_duplicate_summary': '\n'.join(sorted(set([d['cuit'] for d in duplicates]))),
                'default_cuit_no_encontrados': '\n'.join(cuit_no_encontrados),
                'default_warning_message': "Algunos CUITS no están registrados en el sistema. Se usará el contacto genérico.",
                'default_cuits_sin_importe': '\n'.join(cuits_sin_importe),   # << NUEVO
            }
        }


    readonly_file_name = fields.Char(string="Nombre del archivo", compute='_compute_readonly_fields')

    @api.depends('file_name')
    def _compute_readonly_fields(self):
        for rec in self:
            rec.readonly_file_name = rec.file_name

class ImportMoveConfirmationWizard(models.TransientModel):
    _name = 'import.move.confirmation.wizard'
    _description = 'Confirmación de creación de asientos contables'

    non_duplicates_json = fields.Text(string="Datos válidos")
    duplicates_json = fields.Text(string="Duplicados detectados")
    created_count = fields.Integer(string="Asientos creados", readonly=True)
    duplicate_count = fields.Integer(string="Duplicados detectados", readonly=True)
    duplicate_summary = fields.Text(string="Resumen de duplicados")
    cuit_no_encontrados = fields.Text(string="CUITs no encontrados")
    warning_message = fields.Text(
        string='Algunos CUITS no están registrados en el sistema. Se usará el contacto genérico: "Contacto Genérico".'
    )
    cuits_sin_importe = fields.Text(string="CUITs sin importe")
    
    def _create_moves_from_json(self, all_lines):
        created = 0
        lines = json.loads(self.non_duplicates_json or '[]')
        if all_lines:
            lines += json.loads(self.duplicates_json or '[]')

 
        journal = self.env['account.journal'].search([('code', '=', 'FXADM')], limit=1)
        if not journal:
            raise UserError("No se encontró el diario con código FXADM.")

        #Buscar las cuentas una sola vez
        cuenta_debito = self.env['account.account'].search([('code', '=', "1.1.1.02.001")], limit=1)
        cuenta_credito = self.env['account.account'].search([('code', '=', "1.1.3.01.011")], limit=1)

        if not cuenta_debito or not cuenta_credito:
            raise UserError("No se encontraron las cuentas contables necesarias (1.1.1.02.001 y 1.1.3.01.011).")

        for line in lines:
            if not line.get('partner_id'):
                continue

            move = self.env['account.move'].create({
                'move_type': 'entry',
                'journal_id': journal.id,  
                'partner_id': line['partner_id'],
                'date': line['date'],
                'ref': line['ref'],
                'line_ids': [
                    (0, 0, {
                        'name': line.get('concepto') or line.get('ref'),
                        'account_id': cuenta_debito.id,
                        'debit': line['amount_total'],
                        'credit': 0.0,
                    }),
                    (0, 0, {
                        'name': line.get('concepto') or line.get('ref'),
                        'account_id': cuenta_credito.id,
                        'debit': 0.0,
                        'credit': line['amount_total'],
                    }),
                ]
            })
            move.action_post()
            created += 1

        self.created_count = created

        # Mostrar notificación y cerrar el popup
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Importación completada'),
                'message': _(f'Se crearon {created} asientos contables.'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }


    def action_create_all(self):
        return self._create_moves_from_json(all_lines=True)

    def action_create_valid_only(self):
        return self._create_moves_from_json(all_lines=False)


    readonly_duplicate_count = fields.Integer(string="Duplicados detectados", compute='_compute_readonly_fields')
    readonly_duplicate_summary = fields.Text(string="Resumen de duplicados", compute='_compute_readonly_fields')

    @api.depends('duplicate_count', 'duplicate_summary')
    def _compute_readonly_fields(self):
        for rec in self:
            rec.readonly_duplicate_count = rec.duplicate_count
            rec.readonly_duplicate_summary = rec.duplicate_summary


class ImportChoiceWizard(models.TransientModel):
    _name = 'import.choice.wizard'
    _description = 'Elección de tipo de importación'

    def action_import_moves(self):
        """Abre el wizard actual de asientos"""
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'import.move.wizard',
            'view_mode': 'form',
            'target': 'new',
        }

    def action_import_checks(self):
        """Abre el otro wizard que quieras crear"""
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'import.checks.wizard',
            'view_mode': 'form',
            'target': 'new',
        }
