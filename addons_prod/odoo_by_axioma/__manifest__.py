{
    'name': "odoo by axioma",
    'version': '1.0',
    'depends': ['base','sale_management','account', 'l10n_ar', 'l10n_latam_check'],
    'author': "Axioma IT",
    'category': 'Currency',
    'license': 'LGPL-3',
    'description': """
    Update usd rates
    """,
    # data files always loaded at installation
    'data': [
        "views/accounting.xml",

        "data/ganancias_rg4525.xml",
        "data/ganancias_escala.xml",
        "static/security/ir.model.access.csv",
        "views/account_payment_group_report.xml",
        "views/report_payment_group.xml",
        "reports/report_multiretencion_template.xml",
        "views/report_multiretencion.xml",
        "views/apg_views.xml",
        "views/arciba_report.xml",
        "views/sale_form_view.xml",       
        "views/sicore_report.xml",
        "views/res_company.xml",        
        "views/res_partner.xml",
        "views/padron_agip.xml",
        "views/alicuotas_afip.xml",
        "views/agip_mensaje_wizard_view.xml",
        "views/account_payment_report_recibos.xml",
        "views/account_payment_action.xml",
        "views/account_journal.xml",
        "views/stock_lot_custom_views.xml",
        "views/stock_move_line.xml"
        
        
    ],
    'assets': {
        'web.assets_backend': [
            'odoo_by_axioma/static/description/icon.png',
            'odoo_by_axioma/static/src/js/user_menu.js',
        ],
        # 'point_of_sale.assets': [
        #     'odoo_by_axioma/static/src/xml/pos.xml',
        # ],
    },
    # data files containing optionally loaded demonstration data
    'demo': [
        
    ],
}