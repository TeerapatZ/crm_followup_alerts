{
    'name': 'CRM Smart Follow-up Alerts',
    'version': '19.0.1.0.0',
    'summary': 'Automatic reminders for due and overdue CRM activities',
    'description': """
CRM Smart Follow-up Alerts
==========================
Automatically sends reminder emails to salespeople
for due and overdue CRM activities.

First Milestone:
- Daily activity scanning
- Due and overdue reminders
- Reminder event logging
    """,
    'author': 'Teerapat Chuenklin',
    'category': 'Sales/CRM',
    'license': 'LGPL-3',

    'depends': [
        'crm',
        'mail',
    ],
    
    'data': [
    'security/ir.model.access.csv',
    'security/ir_rule.xml',
    'data/ir_cron.xml',
    'views/crm_reminder_log_views.xml',
    "views/res_config_settings_views.xml",
    'data/ir_cron_summary.xml',
],

    'installable': True,
    'application': False,
    
}