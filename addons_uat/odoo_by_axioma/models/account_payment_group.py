from odoo import models, api, fields, _
from odoo.exceptions import ValidationError, UserError 
from datetime import date, datetime, timedelta
import logging
_logger = logging.getLogger(__name__)

 
MAP_PARTNER_TYPE_ACCOUNT_TYPE = {
    'customer': 'inbound',
    'supplier': 'outbound',
}
MAP_ACCOUNT_TYPE_PARTNER_TYPE = {
    'inbound': 'customer',
    'outbound': 'supplier',
}

MAP_MOVE_TYPE_TYPE = {
    'in_invoice': 'outbound',
    'out_invoice': 'inbound',
    'in_refund': 'outbound',
    'out_refund': 'inbound'
}


class AccountPaymentGroup(models.Model):
    _name = "account.payment.group"
    _description = "Payment Group"
    _order = "payment_date desc"
    _inherit = 'mail.thread'

    new_payment_type = fields.Char(
        string='Tipo de pago nuevo',
        required=False,
        default=lambda self: self._context.get('type') if self.partner_type == False else '',
        change_default=True,
    )

    invoice_amount = fields.Monetary(
        string='Monto de facturas',
        default=0,
        required=False,
    )

    payment_invoice = fields.Many2one(
        'account.tax',
        string='Impuesto',
        required=False,
    )
    
    tax = fields.Many2one(
        'account.tax',
        string='Impuestos',
        required=False,
    )

    document_number = fields.Char(
        string='Número de documento',
        copy=False,
        readonly=True,
        states={'draft': [('readonly', False)]},
        index=True,
    )
    
    
    account_internal_type = fields.Char(
        compute='_compute_account_internal_type'
    )
        
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        index=True,
        change_default=True,
        default=lambda self: self.env.company.id,
    )

    payments_amount = fields.Monetary(
        compute='_compute_payments_amount',
        string='Monto de pagos',
    )
    payment_difference = fields.Monetary(
        readonly=True,
        string="Diferencia de pagos",
        compute="_compute_payment_difference",
        help="Difference between selected debt (or to pay amount) and payments amount"
    )
    matched_amount = fields.Monetary(
        currency_field='currency_id',
        string="Importe total",
        readOnly=False,
        default=0
    )
    matched_amount_untaxed = fields.Monetary(
        currency_field='currency_id',
        string="Base imponible",
        readOnly=False,
        default=0
    )
    
    partner_type = fields.Selection(
        [('customer', 'Customer'), ('supplier', 'Vendor')],
        change_default=True,
    )

    move_type = fields.Char(
        string="Tipo de movimiento",
    )
    
    partner_id = fields.Many2one(
        'res.partner',
        string='Contacto',
        required=True,
        readonly=False,
        change_default=True,
        index=True,
    )
    
    commercial_partner_id = fields.Many2one(
        related='partner_id.commercial_partner_id',
    )
    

    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        required=True,
        default=lambda self: self.env.user.company_id.currency_id,
        readonly=True,
    )
    payment_date = fields.Date(
        string='Fecha de pago',
        default=fields.Date.context_today,
        required=True,
        copy=False,
        readonly=True,
        index=True,
    )
    notes = fields.Text(
            string='Notas'
        )
    payment_subtype = fields.Char(
        compute='_compute_payment_subtype'
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('posted', 'Posted'),
        ('cancel', 'Cancelled'),
    ],
        readonly=True,
        default='draft',
        copy=False,
        string="Estado",
        index=True,
    )

    move_lines_domain = [
        ('state', '=', 'posted'),
        ('payment_state', '=', 'not_paid'),
    ]
    
    move_line_ids = fields.Many2many(
        'account.move.line',
        compute='_compute_move_lines',
        readonly=True,
        copy=False
    )

    matched_move_line_ids = fields.Many2many(
            'account.move.line',
            compute='_compute_matched_move_line_ids',
            help='Lines that has been matched to payments, only available after '
            'payment validation',
        )
    payment_ids = fields.One2many(
        'account.payment',
        'payment_group_id',
        string='Lineas de pago',
        ondelete='cascade',
        copy=False,
        readonly=True,
        states={
            'draft': [('readonly', False)],
            'confirmed': [('readonly', False)]},
        auto_join=True,
    )

    to_pay_move_line_ids = fields.Many2many(
        'account.move',
        string="Líneas a pagar",
        help='Este campo contiene las facturas seleccionadas para pagar.',
        copy=False,
        readonly=False,
        states={'draft': [('readonly', False)]},
    )
    pop_up = fields.Boolean(
        compute='_compute_payment_pop_up',
        default=lambda x: x._context.get('pop_up', False),
    )
    
    related_move = fields.Char(
        string = 'Numero de factura asociada'
    )
    
    retention_tax_regimes = fields.Many2many(
        'tax.rates.retention',
        string='Régimen Ganancias aplicado:',
        help='Son los regimenes de retención de ganancias aplicados al pago',
        compute='_compute_retention_taxes',
        copy=False,
        readonly=True,
        states={'draft': [('readonly', True)]}
    )


    def action_open_related_move(self):
        self.ensure_one()
        if self.related_move:
            name = _("account_move")
            res_model = 'account.move'
            res_id = int(self.related_move)

        return {
            'name': name,
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'res_model': res_model,
            'res_id': res_id,
            'target': 'current',
        }

    @api.depends('payment_ids')
    def _compute_retention_taxes(self):
        for rec in self:
            rec.retention_tax_regimes = rec.payment_ids.mapped('retention_tax_regime')

    @api.onchange('related_move')
    def _compute_related_move(self):
        factura_rectificativa = []
        for rec in self:
            if rec.related_move:
                rec.to_pay_move_line_ids = [(4, int(rec.related_move))]

            if rec.to_pay_move_line_ids:
                move_name = rec.to_pay_move_line_ids[0].name
                if rec.account_internal_type == 'outbound':
                    if rec.new_payment_type != 'supplier':
                        factura_rectificativa = rec.env['account.move'].search([
                            ('move_type', '=', 'in_refund'),
                            ('ref', 'ilike', str(move_name))
                        ])
                elif rec.move_type:
                    factura_rectificativa = rec.env['account.move'].search([
                        ('move_type', '=', 'out_refund'),
                        ('ref', 'ilike', str(move_name))
                    ])
                
                if rec.related_move and factura_rectificativa:
                    for fac in factura_rectificativa:
                        rec.to_pay_move_line_ids = [(4, int(fac.id))]



    @api.depends('move_type')
    def _compute_account_internal_type(self):
        for rec in self:
            if rec.move_type:
                rec.account_internal_type = MAP_MOVE_TYPE_TYPE[rec.move_type]
                rec.partner_type = MAP_ACCOUNT_TYPE_PARTNER_TYPE[rec.account_internal_type]
            else:
                rec.account_internal_type = ''


    def _compute_payment_pop_up(self):
        pop_up = self._context.get('pop_up', False)
        for rec in self:
            rec.pop_up = pop_up
        
    @api.depends('partner_type')
    def _compute_payment_subtype(self):
        for rec in self:
            if (rec.partner_type == 'supplier'):
                payment_subtype = 'double_validation'
            else:
                payment_subtype = 'simple'
            
            rec.payment_subtype = payment_subtype



    @api.depends('state','payments_amount')
    def _compute_matched_amounts(self):
        for rec in self:
            if rec.state != 'posted':
                continue
        return
            # damos vuelta signo porque el payments_amount tmb lo da vuelta,
            # en realidad porque siempre es positivo y se define en funcion
            # a si es pago entrante o saliente
            # sign = rec.partner_type == 'supplier' and -1.0 or 1.0
            # rec.matched_amount = sign * sum(
            #     rec.matched_move_line_ids.with_context(
            #         payment_group_id=rec.id).mapped(
            #             'payment_group_matched_amount'))
            # rec.unmatched_amount = rec.payments_amount - rec.matched_amount
    
    @api.depends('payment_ids')
    def _compute_payments_amount(self): 
        for rec in self:
            rec.payments_amount = 0
            for payment in rec.payment_ids:
                rec.payments_amount += payment.amount_company_currency_signed if payment.amount_company_currency_signed > 0 else payment.amount_company_currency_signed * -1

    @api.depends('payment_ids','move_line_ids')
    def _compute_payment_difference(self):
        for rec in self:
            rec.payment_difference = rec.matched_amount - rec.payments_amount
            
            #rec.payments_amount = sum(rec.payment_ids.mapped('signed_amount_company_currency'))

    def _compute_matched_move_line_ids(self):
        """
        Lar partial reconcile vinculan dos apuntes con credit_move_id y
        debit_move_id.
        Buscamos primeros todas las que tienen en credit_move_id algun apunte
        de los que se genero con un pago, etnonces la contrapartida
        (debit_move_id), son cosas que se pagaron con este pago. Repetimos
        al revz (debit_move_id vs credit_move_id)
        """
        for rec in self:
            lines = rec.move_line_ids.browse()
            # not sure why but self.move_line_ids dont work the same way
            payment_lines = rec.payment_ids.mapped('move_line_ids')

            reconciles = rec.env['account.partial.reconcile'].search([
                ('credit_move_id', 'in', payment_lines.ids)])
            lines |= reconciles.mapped('debit_move_id')

            reconciles = rec.env['account.partial.reconcile'].search([
                ('debit_move_id', 'in', payment_lines.ids)])
            lines |= reconciles.mapped('credit_move_id')

            rec.matched_move_line_ids = lines - payment_lines
        
    
    @api.depends('payment_ids.move_line_ids')
    def _compute_move_lines(self):
        for rec in self:
            rec.move_line_ids = rec.payment_ids.mapped('move_line_ids')

    def action_draft(self):
        #self.mapped('payment_ids').action_draft()
        return self.write({'state': 'draft'})
    
    def post(self):
        for rec in self:
            if not rec.payment_ids:
                raise ValidationError(_('Primero debe cargar líneas de pago!'))
            
            #if rec.payment_difference:
                 #raise ValidationError(_('El monto adeudado y el monto a pagar deben ser iguales!'))
            
            #Confirmo los pagos cargados
            rec.payment_ids.sorted(key=lambda l: l.signed_amount).filtered(lambda x: x.state == 'draft').action_post()
            counterpart_aml = rec.payment_ids.mapped('move_line_ids').filtered(lambda r: not r.reconciled)
            move_line_ids = self.getRelatedMoveLines()
            
            for c in counterpart_aml:
                if c.account_id == move_line_ids.account_id:
                    (c + (move_line_ids)).reconcile()
            
            #if counterpart_aml and move_line_ids:
             #   (counterpart_aml + (move_line_ids)).reconcile()
 
            rec.state = 'posted'
    def getRelatedMoveLines(self):
        self.ensure_one()
        move_line_ids = self.env['account.move.line']

        if self.account_internal_type == 'receivable':  # Cobros de clientes
            move_line_ids = self.to_pay_move_line_ids.line_ids.filtered(
                lambda r: r.account_id.account_type == 'asset_receivable' and r.debit > 0
            )

        elif self.account_internal_type == 'outbound':  # Pagos a proveedores
            move_line_ids = self.to_pay_move_line_ids.line_ids.filtered(
                lambda r: r.account_id.account_type == 'liability_payable' and r.credit > 0
            )

        return move_line_ids

    
    def cancel(self):
        #for rec in self:
            #move_lines_ids = self.getRelatedMoveLines()        
            #move_lines_ids.remove_move_reconcile()
            #rec.payment_ids.cancel()
            #rec.payment_ids.write({'invoice_ids': [(5, 0, 0)]})
            
        self.write({'state': 'cancel'})
        return True
    
    def confirm(self):
        
        for rec in self:
            if self.account_internal_type == 'inbound':
                # ME ESTAN pagando, es una factura a un cliente
                # Solo aplicamos retenciones a proveedores
                test1 = '123'
            elif self.account_internal_type == 'outbound':
                related_move_id = int(self.related_move) if isinstance(self.related_move, str) else self.related_move
                related_move = self.env['account.move'].browse(related_move_id)

                # Intentar obtener la compañía desde la factura, si existe
                company = related_move.company_id if related_move and related_move.company_id else rec.company_id

                if not company:
                    raise ValidationError(_("No se pudo determinar la empresa asociada al pago ni desde la factura ni desde el pago actual."))

                self.company_id = company.id

                _logger.error(f"Factura ID: {related_move.id if related_move else 'N/A'} - Empresa usada: {company.name}")

                _logger.error(f"Factura ID: {related_move.id} - Empresa: {company.name if company else 'No encontrada'}")


                es_agente_retencion = company.es_agente_retencion

                accounts = rec.getRelatedMoveLines().mapped('account_id')
                
                if es_agente_retencion:# la empresa en la que se está facturando es agente de retención
                    if len(accounts) > 1:
                        raise ValidationError(_('Las líneas a pagar deben ser de la misma cuenta contable!'))
                    
                    # ESTOY pagando, es una factura a un proveedor
                    # Valido si el proveedor tiene alícuota de retención de Ganancias                 
                    if rec.partner_id.sale_tax_profit:
                       # Busco el diario en la empresa actual
                        journal = self.env['account.journal'].search([
                            ('journal_retention_type', '=', 'ret_gan'),
                            ('journal_retention_application_type', '=', 'aplicada'),
                            ('company_id', '=', company.id)  
                        ], limit=1)

                        # Si no lo encuentra, lo busco en la empresa padre
                        if not journal and company.parent_id:
                            journal = self.env['account.journal'].search([
                                ('journal_retention_type', '=', 'ret_gan'),
                                ('journal_retention_application_type', '=', 'aplicada'),
                                ('company_id', '=', company.parent_id.id)  
                            ], limit=1)

                        _logger.error(f"Diario encontrado: {journal.id if journal else 'No encontrado'}")  
                        
                        if not journal:
                            raise ValidationError(_('Por favor, configure el tipo de retencion a "Retención Ganancias" en el diario contable correspondiente'))
                        if journal and journal.outbound_payment_method_line_ids:
                            first_payment_method = journal.outbound_payment_method_line_ids[0]  # Primer método de pago

                        regimen = rec.partner_id.sale_tax_profit.sudo()
                        monto_neto = rec.matched_amount_untaxed
                        monto_retencion_ganancias = self.getMontoRetencionGanancia(regimen, monto_neto)

                        nuevo_pago_retenciones_ganancias = {
                            'payment_group_id': rec.id,
                            'amount': monto_retencion_ganancias,
                            'journal_id': journal.id,
                            'payment_method_line_id': int(first_payment_method.id),
                            'partner_id': self.partner_id.id,
                            'payment_type': self.account_internal_type,
                            'partner_type': self.partner_type,
                            'retention_tax_regime': regimen.id,
                            'retention_net_amount': monto_neto,
                            'payment_ret_type': 'ret_gan'
                        }
                        rec.payment_ids = [(0, 0, nuevo_pago_retenciones_ganancias)]
                        
                    # Valido si el proveedor tiene alícuota de retención  (en este caso de arba(queda pendiente que el cliente tenga una sola alicuota de retencion))
                    if rec.partner_id.sale_tax_retention:
                        # Busco el diario en la empresa actual
                        journal = self.env['account.journal'].search([
                            ('journal_retention_type', '=', 'ret_iibb'),
                            ('journal_retention_application_type', '=', 'aplicada'),
                            ('company_id', '=', company.id)  
                        ], limit=1)
                        # Si no lo encuentra, lo busco en la empresa padre
                        if not journal and company.parent_id:
                            journal = self.env['account.journal'].search([
                                ('journal_retention_type', '=', 'ret_iibb'),
                                ('journal_retention_application_type', '=', 'aplicada'),
                                ('company_id', '=', company.parent_id.id)  
                            ], limit=1)
                        _logger.error(f"Diario encontrado: {journal.id if journal else 'No encontrado'}")  

                        if not journal:
                            raise ValidationError(_('Por favor, configure el tipo de retención a "Retención IBB" en el diario contable correspondiente en la empresa padre o la sucursal.'))
                        if journal and journal.outbound_payment_method_line_ids:
                            first_payment_method = journal.outbound_payment_method_line_ids[0]  # Primer método de pago out del diairo
                            _logger.error(f"id metodo de pago {first_payment_method.id} ") 
                            
                        tax = rec.partner_id.sale_tax_retention.sudo()
                        monto_retencion_iibb = rec.matched_amount_untaxed * (tax.amount / 100)
                        nuevo_pago_retenciones_iibb = {
                            'payment_group_id': rec.id,
                            'amount': monto_retencion_iibb,
                            'currency_id': 19,
                            'journal_id': journal.id,
                            'payment_method_line_id': int(first_payment_method.id),
                            'partner_id': self.partner_id.id,
                            'payment_type': self.account_internal_type,
                            'partner_type': self.partner_type,
                            'retention_net_amount': rec.matched_amount_untaxed,
                            'alicuota_ret_iibb_aplicada': rec.partner_id.sale_tax_retention.amount,
                            'payment_ret_type': 'ret_iibb'
                        }
                        rec.payment_ids = [(0, 0, nuevo_pago_retenciones_iibb)]
                        
    
        self.write({'state': 'confirmed'})

    
    def getMontoRetencionGanancia(self,regimen,monto_neto):
        monto = 0
        facturado_mes = 0
        retenido_mes = 0
        diferencia_facturado = 0
        _logger.error("function getmontoRet")
        
        currentMonth = datetime.now().month
        currentYear = datetime.now().year
        
        primer_dia_mes = self.get_first_date_of_current_month(currentYear,currentMonth)
        ultimo_dia_mes = self.get_last_date_of_month(currentYear,currentMonth)
        _logger.error(f"primer dia del mes {primer_dia_mes}")
        _logger.error(f"ultimo dia del mes {ultimo_dia_mes}")
        
        pagos_mes_cliente = self.env['account.payment'].search([('partner_id','=', self.partner_id.id),('state', 'in', ['paid', 'in_process']),('date','>=',primer_dia_mes),('date','<=',ultimo_dia_mes)])
        _logger.error(f"partner{self.partner_id.name}")
        
        _logger.error(f"Pagos en el mes del cliente !! {pagos_mes_cliente}")
        
        pagos_regimen = pagos_mes_cliente.filtered(lambda x: x.retention_tax_regime == regimen)
        _logger.error(f"PAGOS REGIMEN!! {pagos_regimen}")
        #Obtengo el facturado total en el mes para ese cliente para ese régimen.
        facturado_mes = sum(c.retention_net_amount for c in pagos_regimen)
        _logger.error(f"facturado_mes!! {facturado_mes}")
        
        #Obtengo el retenido total en el mes para ese cliente para ese régimen.
        retenido_mes = sum(c.amount for c in pagos_regimen)
        _logger.error(f"retenido_mes!! {retenido_mes}")


        if monto_neto + facturado_mes > regimen.min_not_taxable:
            diferencia_facturado = (monto_neto + facturado_mes - regimen.min_not_taxable)
      

        else:
         
            
            return 0

        
                
        #diferencia_facturado = monto_neto + facturado_mes - regimen.min_not_taxable - retenido_mes
        
        #Aún no se alcanza el minimo para retenerle ganancias
        if (diferencia_facturado <= 0):
           
            return 0
        
        #Valido si el calculo es por tabla maestra o por escala
        if regimen.enrolled_depends_scale:
           
            row_escala = self.env['tax.rates.profit'].search([('from_amount', '<=', diferencia_facturado), ('to_amount', '>', diferencia_facturado)],limit=1)

            _logger.error(f"ROW ESCALA {row_escala.name}")
            #esto no debería suceder
            if not row_escala:
           
                return monto -1
            _logger.error(f"monto fijo{row_escala.fixed_amount}")
            _logger.error(f"diferencia_facturado{diferencia_facturado}")
            _logger.error(f"base minima imponible{row_escala.min_amount_ret}")
            _logger.error(f"alicuota{row_escala.plus_rate/100}")
            
            monto = row_escala.fixed_amount + (diferencia_facturado - row_escala.min_amount_ret) * row_escala.plus_rate/100 
            monto = monto - retenido_mes
        else:
            _logger.error("entro5")
            monto = abs((diferencia_facturado * regimen.enrolled_rate / 100) - retenido_mes)
         
        _logger.error(f"MONTO {monto}")
        _logger.error(f"regimen {regimen.name}")
        
        return monto

    
    def get_first_date_of_current_month(self, year, month):
        first_date = datetime(year, month, 1)
        return first_date.strftime("%Y-%m-%d")
    
    def get_last_date_of_month(self, year, month):
        if month == 12:
            last_date = datetime(year, month, 31)
        else:
            last_date = datetime(year, month + 1, 1) + timedelta(days=-1)

        return last_date.strftime("%Y-%m-%d")
    
    @api.onchange('to_pay_move_line_ids')
    def update_amounts_juani(self):
        for rec in self:
            for line in rec.to_pay_move_line_ids:
                rec.document_number = line.name
                if self.account_internal_type == 'outbound':
                    rec.matched_amount += line.amount_residual_signed * -1
                    rec.matched_amount_untaxed += line.amount_untaxed_signed * -1 
                else:
                    rec.matched_amount += abs(line.amount_residual_signed)
                    rec.matched_amount_untaxed += abs(line.amount_untaxed_signed) 
            

    name = fields.Char(
        string='Nombre',
        compute='_compute_name',
        store=True,
    )


    @api.depends('partner_type')
    def _compute_name(self):
        for record in self:
            if not record.id:
                record.name = "Borrador"
            else:
                if record.partner_type == 'customer':
                    tipo = "Recibo de pago:"
                elif record.partner_type == 'supplier':
                    tipo = "Orden de pago:"
                else:
                    tipo = "Pago:"
                record.name = f"{tipo} {str(record.id).zfill(8)}"

    matched_amount_copy = fields.Monetary( #creo otro campo matched_amount porque al original no me lo permite ponerlo como readonly en la vista
        string='Importe total',
        compute='_compute_matched_amount_copy',
        store=True,
        currency_field='currency_id',
    )

    @api.depends('matched_amount')
    def _compute_matched_amount_copy(self):
        for rec in self:
            rec.matched_amount_copy = rec.matched_amount

