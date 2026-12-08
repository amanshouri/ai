# -*- coding: utf-8 -*-
{
    'name': "Artarad Kardex Report",

    'summary': """
       Kardex for products
    """,

    'description': """
    """,

    'author': "Artarad Team",
    
    'website': "https://www.artadoo.ir",

    'category': 'stock',
    
    'version': '19.0.1.0.1',
    'external_dependencies': {'python': ['openpyxl', 'jdatetime']},

    'depends': ['web', 'stock', 'stock_account','stock_landed_costs'],

    'data': [
        'security/kardex_groups.xml',
        'security/ir.model.access.csv',
        'wizard/kardex_xlsx_report.xml',
    ],
    
    'installable': True,
    
    'auto_install': False,
}