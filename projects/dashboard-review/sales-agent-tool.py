# Odoo AI server action. Required string parameter: period (YYYY-MM-DD/YYYY-MM-DD).
try:
    report_env = env(su=False)
    if env.uid == 1 or not report_env.user.has_group('account.group_account_invoice'):
        raise UserError('Invoicing access is required.')
    parts = period.split('/')
    if len(parts) != 2 or any(len(value) != 10 for value in parts):
        raise UserError('Use YYYY-MM-DD/YYYY-MM-DD.')
    start = datetime.date.fromisoformat(parts[0])
    end = datetime.date.fromisoformat(parts[1])
    if start > end or (end - start).days > 366:
        raise UserError('Select an ordered range of up to 367 days.')
    ai['result'] = report_env['farolin.sales.dashboard']._farolin_ai_payload({'date_from': start.isoformat(), 'date_to': end.isoformat()})
except (ValueError, TypeError):
    raise UserError('Use valid dates in YYYY-MM-DD/YYYY-MM-DD format.')
