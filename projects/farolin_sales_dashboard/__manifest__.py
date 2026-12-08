{
    'name': 'Farolin Interactive Sales Dashboard',
    'summary': 'Interactive invoice sales report inside Odoo Dashboards',
    'author': 'Farolin',
    'version': '19.0.1.2.11',
    'category': 'Accounting/Accounting',
    'license': 'LGPL-3',
    'depends': ['account', 'sale_management', 'web', 'spreadsheet_dashboard', 'ai', 'stock', 'product_expiry'],
    'data': ['views/dashboard.xml', 'views/ai_settings.xml', 'views/expiry.xml',
             'ir.model.access.csv', 'targets_views.xml'],
    'assets': {'web.assets_backend': [
        'farolin_sales_dashboard/static/src/dashboard.js',
        'farolin_sales_dashboard/static/src/dashboard.xml',
        'farolin_sales_dashboard/static/src/dashboard.scss',
        'farolin_sales_dashboard/static/src/expiry.js',
        'farolin_sales_dashboard/static/src/expiry.xml',
        'farolin_sales_dashboard/static/src/expiry.scss',
    ]},
    'installable': True,
    'application': False,
}

