# Appended to the existing dashboard module, after the two reviewed helper files.
class FarolinTelegramScheduledReports(models.AbstractModel):
    _inherit = 'farolin.sales.dashboard'

    @api.model
    def _cron_farolin_telegram_daily(self):
        # Prevent neutralized staging/development copies from using production credentials.
        if self.env.cr.dbname != EXPECTED_DB:
            return False
        if not self.env.user.has_group('base.group_system'):
            raise UserError('Telegram reporting requires an administrator service user.')
        report_date = str(datetime.now(ZoneInfo('Asia/Tehran')).date() - timedelta(days=1))
        key = 'farolin.telegram.delivery.%s.%s' % (self.env.ref('base.main_company').id, report_date)
        params = self.env['ir.config_parameter']
        if params.search_count([('key', '=', key)]):
            # Includes uncertain outcomes: an administrator must inspect before retrying.
            return False
        day, text, payload = build_farolin_daily_report(self.env, report_date)
        return send_farolin_telegram(self.env, day, text)
