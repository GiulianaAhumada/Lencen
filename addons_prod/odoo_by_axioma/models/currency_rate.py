from odoo import models, api
import requests, datetime

class CurrencyUpdate(models.Model):
    _inherit = 'res.currency.rate'
    
    def get_usd_currency_rate(self):
        url = 'https://api-dolar-argentina.herokuapp.com/api/nacion'
        r = requests.get(url)
        data = r.json()
        sellRate = data['venta']
        current_date = datetime.datetime.now().date()

        todayRate = self.search([('currency_id', '=', 2),('name','=', current_date)])

        if(todayRate):
            todayRate['inverse_company_rate'] = sellRate
            self.update(todayRate)
        else:
            self.create({'currency_id': 2, 'write_date': current_date, 'inverse_company_rate': sellRate, 'name': current_date})