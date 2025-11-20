from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date, datetime, timedelta

class AccountPayment(models.Model):
    _inherit = "account.payment"
    
    #idDiarioRetencionIIBBSufrida = 16
    #idDiarioRetencionGananciaAplicada = 17
    
    #idDiarioRetencionIIBBSufrida = 35
    #idDiarioRetencionGananciaAplicada = 34

    alicuota_ret_iibb_aplicada = fields.Float(string='Alícuota de retención IIBB')
    
    payment_group_id = fields.Many2one(
        'account.payment.group',
        'Payment Group',
        ondelete='cascade',
        readonly=True
    )
    
    payment_ret_type = fields.Selection(
        [('normal', 'Pago ordinario'), ('ret_iibb', 'Retención IIBB'),('ret_gan', 'Retención Ganancias'),('ret_suss', 'Retención SUSS')],
        change_default=True,
    )
    
    retention_tax  = fields.Many2one('account.tax', string='Impuesto de retención', context={'active_test': False}, domain = [["active","=",True],["type_tax_use","=","purchase"],["is_perception","=",True]])
    
    retention_number = fields.Char('Número de retención')
    
    retention_net_amount = fields.Monetary(
        string='Importe base de retención',
        currency_field='company_currency_id',
    )
    
    ret_billed_acum_amount = fields.Monetary(
        string='Monto acumulado facturado de Ganancias del período',
        currency_field='company_currency_id',
        readonly=True,
        compute='_compute_retention_amount'
    )
    ret_number = fields.Char(
        string='Número de retención',
        compute='_compute_retention_number',
        store=True
    )    
    ret_taxed_acum_amount = fields.Monetary(
        string='Monto acumulado retenido de Ganancias del período',
        currency_field='company_currency_id',
        readonly=True,
        compute='_compute_retention_amount'
    )
    
    ret_min_amount = fields.Monetary(
        string='Mínimo no imponible',
        currency_field='company_currency_id',
        compute='_compute_ret_min_amount',
        readonly=True
    )
    
    retention_tax_regime = fields.Many2one(
        'tax.rates.retention',
        string='Retención ganancias',
        readonly=True,
        tracking=True,
        states={'draft': [('readonly', False)]},
        ondelete='restrict',
    )
        
    payment_group_company_id = fields.Many2one(
        related='payment_group_id.company_id',
        string='Payment Group Company',
    )

            
    move_line_ids = fields.One2many('account.move.line', 'payment_id', readonly=True, copy=False, ondelete='restrict')

    signed_amount_company_currency = fields.Monetary(
        string='Payment Amount on Company Currency',
        currency_field='company_currency_id',
    )
    
    signed_amount = fields.Monetary(
        string='Payment signed amount',
        currency_field='company_currency_id',
    )
    
    @api.depends('name')
    def _compute_retention_number(self):
        for rec in self:
            if rec.name:
                rec.ret_number = rec.name.split('/')[-1]
            else:
                rec.ret_number = False     
    @api.depends('retention_tax_regime','partner_id')
    def _compute_retention_amount(self):
        currentMonth = datetime.now().month
        currentYear = datetime.now().year
        primer_dia_mes = self.get_first_date_of_current_month(currentYear,currentMonth)
        ultimo_dia_mes = self.get_last_date_of_month(currentYear,currentMonth)
        for rec in self:
            pagos_mes_cliente = self.search([('partner_id','=', rec.partner_id.id), ('state','=', 'posted'), ('date','>=',primer_dia_mes),('date','<=',ultimo_dia_mes)])

            pagos_regimen = pagos_mes_cliente.filtered(lambda x: x.retention_tax_regime == rec.retention_tax_regime)

            #Obtengo el facturado total en el mes para ese cliente para ese régimen.
            rec.ret_billed_acum_amount = sum(c.retention_net_amount for c in pagos_regimen)
            rec.ret_taxed_acum_amount = sum(c.amount for c in pagos_regimen)

    
    @api.depends('retention_tax_regime')
    def _compute_ret_min_amount(self):
        for rec in self:
            rec.ret_min_amount = rec.retention_tax_regime.min_not_taxable
            
    #@api.depends('amount', 'payment_type', 'partner_type', 'amount_company_currency')
    @api.onchange('amount')
    def _compute_signed_amount(self):
        for rec in self:
            sign = 1.0
            rec.signed_amount_company_currency = 400
            if ((rec.partner_type == 'supplier' and rec.payment_type == 'inbound') or
                (rec.partner_type == 'customer' and rec.payment_type == 'outbound')):
                sign = -1.0
            
            rec.signed_amount = rec.amount and rec.amount * sign
            rec.signed_amount_company_currency = rec.signed_amount
            #rec.signed_amount_company_currency = (rec.amount_company_currency and rec.amount_company_currency * sign)
    
    @api.onchange('journal_id')
    def _onchange_journal_set_ret_type(self):
        for rec in self:
            rec.payment_ret_type = 'normal'
            if rec.journal_id and rec.journal_id.journal_retention_type in ('ret_iibb','ret_gan'):
                rec.payment_ret_type = rec.journal_id.journal_retention_type

    def get_first_date_of_current_month(self, year, month):
        first_date = datetime(year, month, 1)
        return first_date.strftime("%Y-%m-%d")
    
    def get_last_date_of_month(self, year, month):
        if month == 12:
            last_date = datetime(year, month, 31)
        else:
            last_date = datetime(year, month + 1, 1) + timedelta(days=-1)

        return last_date.strftime("%Y-%m-%d")
