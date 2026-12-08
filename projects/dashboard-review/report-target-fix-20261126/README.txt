Sales management report target display fix, 2026-11-26
Confirmed actual ERP payload has all six targets (sum4250), even when actual_cartons=None. The AI report had incorrectly combined these independent states.
All five numeric report sections now render from the access-checked ORM payload; AI receives a separate action-only prompt in JSON mode. Validate one-to-three bounded single-line proposals; invalid output cannot append a second numeric report. Chat prompt also distinguishes target vs conversion.
18 local management/Telegram tests passed. Test3 module upgrade succeeded; actual OpenAI integration with a controlled six-target/missing-conversion fixture passed. Telegram splitting/rejoin passed; no Telegram message sent. Stage originally lacked production telegram_reports.py; unchanged production transport copied to the stage workspace for this test only.
Manual ERP backup ready2026-11-26 17:42:34 UTC, revision15ba86b9.
PR13 merged: https://github.com/adminfarolin/odoo19/pull/13
Merge78d9a36e8c0daf8eb241447127c99f0551cea33a
Production final verification pending.

COMPLETED: ERP installed19.0.1.2.5 and all three release files matched SHA256. Native build_farolin_daily_report generated the actual November1-25 report with real OpenAI action proposals. Six target lines retained2400/300/100/450/500/500, actual carton unknown only for groups missing conversion. Full server facts were present, no invalid AI fallback, Telegram split/rejoin preserved all text. No Telegram test message sent and delivery ledger untouched.
Cron74 active=True, failure_count0, nextcall2026-11-27 15:00UTC =18:30Tehran. Production SH build reports Test Warning, as prior baseline; actual registry and live native preview succeeded. No target, packaging, stock, accounting or cron configuration records changed.
Evidence erp-report-targets-verified.jpg and test3-openai-verified.jpg.

Explicit user-requested corrected report resend completed from native Odoo on2026-11-26 21:22:22+03:30. Report November1-25, all six carton targets verified before send. Group منشوری - فارولین, two confirmed messages13 and14, receipt state sent. Manual idempotency suffix2026-11-25-target-fix-resend-2026-11-26; standard daily ledger and cron unchanged. Report marked نسخه اصلاح‌شده. No token copied from Odoo.
