"""Run in production Odoo shell. Creates a disabled, reviewable native schedule.
Activate only after the scheduler method is deployed and tested.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

if env.cr.dbname != 'farolin-odoo19-erp-28643205':
    raise RuntimeError('Production database mismatch.')
job_name = 'Farolin daily sales AI report to Telegram - 18:30 Tehran'
jobs = env['ir.cron'].search([('name', '=', job_name)])
if len(jobs) > 1:
    raise RuntimeError('Duplicate scheduled jobs require review.')
local_now = datetime.now(ZoneInfo('Asia/Tehran'))
next_local = local_now.replace(hour=18, minute=30, second=0, microsecond=0)
if next_local <= local_now:
    next_local += timedelta(days=1)
next_utc = next_local.astimezone(timezone.utc).replace(tzinfo=None)
values = {
    'name': job_name,
    'model_id': env['ir.model']._get('farolin.sales.dashboard').id,
    'state': 'code',
    'code': 'model._cron_farolin_telegram_daily()',
    'user_id': env.ref('base.user_admin').id,
    'interval_number': 1,
    'interval_type': 'days',
    'nextcall': next_utc,
    'active': False,
}
if jobs:
    if jobs.active:
        raise RuntimeError('Existing active job left unchanged.')
    jobs.write(values)
else:
    jobs = env['ir.cron'].create(values)
jobs.ir_actions_server_id.write({'group_ids': [(6, 0, [env.ref('base.group_system').id])]})
env.cr.commit()
print({'native_cron_id': jobs.id, 'active': jobs.active, 'next_run_Tehran': next_local.isoformat(), 'nextcall_UTC': str(jobs.nextcall)})
