{
    'name': "padron_arba_by_axioma",
    'version': '1.0',
    'depends': ['base','account','l10n_ar','stock', 'odoo_by_axioma'],
    'author': "Axioma IT",
    'category': 'Currency',
    'license': 'LGPL-3',
    'description': """
    padron_arba_by_axioma"
    """,
    # data files always loaded at installation
    'data': [
        "views/menu_padron_arba.xml",
        "static/security/ir.model.access.csv",
        "views/padron_arba.xml",
        "views/res_partner.xml"
    ],
   
     'installable': True,
    'auto_install': False,
    
    'assets': {
        'web.assets_backend': [
         
        ],
    },
    # data files containing optionally loaded demonstration data
    'demo': [
        
    ],
}
