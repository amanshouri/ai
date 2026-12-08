Report-only historical AED target estimates, 2026-11-26. User requested calculating proposed AED goals then explicitly correcting the report.
Baseline August1-October31 2026: PZ net160832.54AED /4820.5cartons =33.3642858624624AED/carton; carton goal2400 ->80074.29AED. Monthly reconciliation: Aug24559.37/726.375; Sep59274.26/1777.875; Oct76998.91/2316.25. Decimal arithmetic independently checked.
Estimate never overwrites approved target records. Only complete explicit carton mappings and positive coherent historical quantities/value permit an estimate. Previous three full months are anchored to the target month; no partial-month/future history. Current dashboard filters do not narrow the full-group historical baseline; filtered attainment withheld. Company context and ORM access enforced.
21 local management/Telegram tests passed. Test3 ORM integration passed with rollback-only target/mapping fixtures and controlled dashboard history, including manual target precedence, missing conversion and filter behavior.
Manual ERP backup2026-11-26 18:04:26UTC, revision78d9a36e.
PR14 https://github.com/adminfarolin/odoo19/pull/14 merged a0a8df9b95825baa219b17f748bef1222423a2e0.
Production verification pending.

Footer clarification follow-up commit541d0a2d597b6813bf252187891824d8b8b7ab19 applied to erp after PR14: remove the now-outdated statement that no target is estimated, explicitly distinguish historical AED estimates from approved goals and retain no-guessed-carton-conversion policy. 21 tests rerun after footer change and passed.

COMPLETED: ERP installed19.0.1.2.6, four release file hashes matched (including the footer follow-up). Actual Nov1-25 management payload produced PZ report-only estimate80074.29AED, attainment132.89%, basisAug1-Oct31. Other five groups correctly withheld estimates.
Actual native build_farolin_daily_report + OpenAI preview passed; all six carton goals retained, estimated goal/date/attainment labels and explanatory footer present, multipart split/rejoin preserved text. No Telegram message sent during this correction.
All six November approved target records still have amount_defined=False and amount_aed=0; no source target/packaging/stock/accounting data overwritten. Native cron74 remains active, next2026-11-27 15:00UTC =18:30Tehran. Latest footer build Test Success; prior module upgrade completed and actual production registry verified.

Explicit user-requested resend completed2026-11-26 21:44:05+03:30 from native Odoo. Report Nov1-25 includes estimated PZ amount80074.29AED and relative attainment, all6carton targets, correct footer. Two Telegram messages15 and16 confirmed sent to منشوری - فارولین. Manual ledger suffix2026-11-25-aed-estimate-resend-2026-11-26; standard daily receipt and cron unchanged.
