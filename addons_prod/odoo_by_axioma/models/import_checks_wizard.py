from odoo import models, fields, api, _
from odoo.exceptions import UserError
import base64, io, csv, json, datetime
from openpyxl import load_workbook
import datetime
import logging
_logger = logging.getLogger(__name__)
class ImportChecksWizard(models.TransientModel):
    _name = 'import.checks.wizard'
    _description = 'Importar Cheques'

    file = fields.Binary(string="Archivo", required=True)
    file_name = fields.Char(string="Nombre del archivo")
    readonly_file_name = fields.Char(
        string="Nombre de archivo",
        compute="_compute_readonly_file_name"
    )

    @api.depends('file_name')
    def _compute_readonly_file_name(self):
        for rec in self:
            rec.readonly_file_name = rec.file_name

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
        binary_data = stream.read()
        try:
            text = binary_data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = binary_data.decode('latin-1')  # fallback
        reader = csv.DictReader(io.StringIO(text))
        return self._prepare_lines(list(reader))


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
        warnings = []
        serializable_rows = []

        for row in rows:
            new_row = {}

            # Normalizar todos los valores del Excel
            for k, v in row.items():
                if isinstance(v, (datetime.date, datetime.datetime)):
                    new_row[k] = v.isoformat()
                elif isinstance(v, str):
                    new_row[k] = v.strip()
                else:
                    new_row[k] = v

            # Capturar específicamente tipo de emisión
            tipo_val = row.get('tipo de emision')
            if isinstance(tipo_val, str):
                new_row['tipo de emision'] = tipo_val.strip()
            else:
                new_row['tipo de emision'] = ''

            # Capturar específicamente fecha de emisión del cheque
            fecha_val = row.get('Fecha de emisión') or row.get('Fecha de emisión del cheque')
            if isinstance(fecha_val, (datetime.date, datetime.datetime)):
                new_row['fecha_emision_cheque'] = fecha_val.strftime("%Y-%m-%d")
            elif isinstance(fecha_val, str):
                try:
                    fecha_dt = datetime.datetime.strptime(fecha_val.strip(), "%d/%m/%Y").date()
                    new_row['fecha_emision_cheque'] = fecha_dt.strftime("%Y-%m-%d")
                except Exception:
                    new_row['fecha_emision_cheque'] = fecha_val.strip()
            else:
                new_row['fecha_emision_cheque'] = ''

            fecha_pago_val = row.get('Fecha de Pago')
            if isinstance(fecha_pago_val, (datetime.date, datetime.datetime)):
                new_row['fecha_pago'] = fecha_pago_val.strftime("%Y-%m-%d")
            elif isinstance(fecha_pago_val, str):
                try:
                    fecha_dt = datetime.datetime.strptime(fecha_pago_val.strip(), "%d/%m/%Y").date()
                    new_row['fecha_pago'] = fecha_dt.strftime("%Y-%m-%d")
                except Exception:
                    new_row['fecha_pago'] = fecha_pago_val.strip()
            else:
                new_row['fecha_pago'] = ''

            # Validación básica
            if not new_row.get('Monto'):
                warnings.append(f"Cheque {new_row.get('N° de cheque')} sin monto.")

            serializable_rows.append(new_row)

        return serializable_rows, warnings


    def action_import(self):
        lines, warnings = self._parse_file()

        # --- Validaciones extra ---
        duplicates = []
        cuits_sin_importe = []

        # Traer todos los pagos existentes y armar diccionario de cheques
        existing_payments = self.env['account.payment'].search([])
        existing_cheques = {
            str(p.l10n_latam_check_number).strip(): p.name
            for p in existing_payments
            if p.l10n_latam_check_number
        }

        # Llevar un set de cheques ya vistos en el archivo
        seen_cheques = set()
        duplicate_cheques_set = set()  # 🔹 Para almacenar duplicados exactos
        for line in lines:
            cheque_num_raw = line.get('N° de cheque')
            if not cheque_num_raw:
                continue

            cheque_num = str(cheque_num_raw).strip()

            # Duplicados en la base de datos
            if cheque_num in existing_cheques:
                duplicates.append(f"{cheque_num} (Pago: {existing_cheques[cheque_num]})")
                duplicate_cheques_set.add(cheque_num)  # 🔹 agregar al set

            # Duplicados dentro del mismo archivo
            if cheque_num in seen_cheques:
                duplicates.append(f"{cheque_num} (Duplicado en archivo)")
                duplicate_cheques_set.add(cheque_num)  # 🔹 agregar al set
            else:
                seen_cheques.add(cheque_num)

        # CUITs inexistentes (se podrían chequear acá, opcional)
        cuit_no_encontrados = []

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'import.checks.confirmation.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': dict(
                self.env.context,
                default_non_duplicates_json=json.dumps(lines, default=str),
                default_warning_message="\n".join(warnings) if warnings else "Verifique los datos antes de importar.",
                default_duplicate_count=len(duplicates),
                default_duplicate_summary=", ".join(duplicates),
                default_cuits_sin_importe=", ".join(cuits_sin_importe),
                default_cuit_no_encontrados=", ".join(cuit_no_encontrados),
                duplicate_cheques_set=list(duplicate_cheques_set),  # 🔹 PASARLO AL CONTEXTO
            ),
        }




class ImportChecksConfirmationWizard(models.TransientModel):
    _name = 'import.checks.confirmation.wizard'
    _description = 'Confirmación de importación de cheques'

    non_duplicates_json = fields.Text(string="Datos válidos")
    warning_message = fields.Text(string="Avisos")
    # 🔹 Campos para las validaciones extra
    duplicate_count = fields.Integer(string="Cantidad duplicados", readonly=True)
    duplicate_summary = fields.Text(string="Resumen duplicados", readonly=True)
    readonly_duplicate_count = fields.Integer(
        string="Cantidad duplicados", compute="_compute_readonly"
    )
    readonly_duplicate_summary = fields.Text(
        string="Resumen duplicados", compute="_compute_readonly"
    )

    cuit_no_encontrados = fields.Text(string="CUITs no encontrados", readonly=True)
    cuits_sin_importe = fields.Text(string="CUITs sin importe", readonly=True)

    @api.depends('duplicate_count', 'duplicate_summary')
    def _compute_readonly(self):
        for rec in self:
            rec.readonly_duplicate_count = rec.duplicate_count
            rec.readonly_duplicate_summary = rec.duplicate_summary
    def action_create_all(self):
        return self._create_payments(json.loads(self.non_duplicates_json or '[]'))

    def action_create_valid_only(self):
        """
        Crear solo los pagos válidos (no duplicados ni sin monto)
        """
        lines = json.loads(self.non_duplicates_json or '[]')
        duplicate_cheques = set(self.env.context.get('duplicate_cheques_set', []))

        valid_lines = []
        for line in lines:
            cheque_num = str(line.get('N° de cheque')).strip()
            monto = line.get('Monto')
            if cheque_num in duplicate_cheques:
                continue
            if not monto or float(str(monto).replace('$','').replace(',','')) <= 0:
                continue
            valid_lines.append(line)

        if not valid_lines:
            raise UserError(_("No hay cheques válidos para crear pagos."))

        # ⚡ PASO CORRECTO: pasar valid_lines directamente
        return self._create_payments(valid_lines)

    def _create_payments(self, lines):
        # ⚡ Ajustá el código del diario según tu Odoo
        journal = self.env['account.journal'].search([('code', '=', 'CHTER')], limit=1)
        if not journal:
            raise UserError("No se encontró el diario con código CHTER.")

        cuenta_debito = self.env['account.account'].search([('code', '=', "1.1.1.02.001")], limit=1)
        cuenta_credito = self.env['account.account'].search([('code', '=', "1.1.3.01.011")], limit=1)
        if not cuenta_debito or not cuenta_credito:
            raise UserError("No se encontraron las cuentas configuradas.")

        created = 0
        for line in lines:
            monto_raw = line.get('Monto') or 0
            try:
                amount = float(str(monto_raw).replace('$', '').replace(',', ''))
            except Exception:
                amount = 0.0
            if amount <= 0:
                continue

            partner_generico = self.env['res.partner'].search([('name', '=', 'Contacto genérico')], limit=1)
            if not partner_generico:
                raise UserError(_("No se encontró el contacto genérico."))

            vat_partner = line.get('Emitido por')
            vat_emisor = line.get('Tipo de Documento del Emisor')
            partner = self.env['res.partner'].search([('vat', '=', vat_partner)], limit=1)
            linked_partner = partner.ref_adm_id if partner and partner.ref_adm_id else partner_generico
            fecha_pago_excel = line.get('fecha_pago')
            fecha_pago_odoo = fields.Date.to_date(fecha_pago_excel) if fecha_pago_excel else False

            fecha_excel = line.get('fecha_emision_cheque')
            fecha_odoo = fields.Date.to_date(fecha_excel) or fields.Date.context_today(self)

            payment_method_line = self.env['account.payment.method.line'].search([
                ('journal_id', '=', journal.id),
                ('payment_type', '=', 'inbound')
            ], limit=1)
            if not payment_method_line:
                raise UserError(_("No se encontró un método de pago de entrada para el diario %s") % journal.display_name)

            tipo_emision_get = (line.get("tipo de emision") or "").strip()
            if tipo_emision_get == "a la orden":
                tipo_emision = "a_la_orden"
            elif tipo_emision_get == "no a la orden":
                tipo_emision = "no_orden"
            else:
                tipo_emision = False

            payment_vals = {
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': linked_partner.id,
                'amount': amount,
                'journal_id': journal.id,
                'payment_method_line_id': payment_method_line.id,
                'date': fecha_odoo,
                'ref': f"Cheque {line.get('N° de cheque')} - {line.get('tipo de emision')}",
                'l10n_latam_check_number': line.get('N° de cheque'),
                'banco_emisor': line.get('Banco emisor'),
                'tipo_emision': tipo_emision,
                'fecha_emision_cheque': fecha_odoo,
                'l10n_latam_check_issuer_vat': vat_emisor,
                'date': fecha_pago_odoo,
            }

            payment = self.env['account.payment'].create(payment_vals)
            payment.action_post()

            move = payment.move_id
            if move:
                for ml in move.line_ids:
                    if ml.debit > 0:
                        ml.account_id = cuenta_debito.id
                    elif ml.credit > 0:
                        ml.account_id = cuenta_credito.id

            created += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Importación completada'),
                'message': _(f'Se crearon {created} pagos de cheques.'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }