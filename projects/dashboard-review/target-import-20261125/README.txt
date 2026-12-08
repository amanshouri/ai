Target import release 2026-11-25
Source SHA256 33b4535f0cc2e01feba7989a1ff6018c3b2604221c5730a980eab5a26cdbb871
Months November 2026 through February 2027, explicitly confirmed by user.
6 exact product sets / 27 unique SKU codes / 4250 cartons per month / 24 records.
No AED targets in source; amount_defined=False, analysis target_net_aed=None.
All ERP products uniquely matched, including Ben Croissant 9999165. Test3 did not contain this new product; one disposable fixture used in the rollback-only test, then verified absent.
Test3 upgrade succeeded; import constraints and payload passed, all records rolled back.
15 existing management/Telegram local tests passed.
Manual ERP backup ready 2026-11-25 06:24:02 UTC, revision 66200d92.
PR12 merged: https://github.com/adminfarolin/odoo19/pull/12
Merge revision 15ba86b9f094b656fed8ec520aadafdf8f5d3684
Production import pending build validation.
No carton-unit conversions inferred; no messages sent or cron changed.

COMPLETED: ERP version 19.0.1.2.4 files matched SHA256 of the tested package. Production SH status Test Warning (baseline also Warning); actual registry, module upgrade, ORM import and UI worked.
24 records committed atomically. Independent fresh transaction verified each month, exact 27 SKU codes and source grouping, 4250 cartons per month, all AED target flags undefined. Management payload verified six groups and None monetary targets before commit.
Category scope compatibility and category/product overlap passed after correcting a test fixture that omitted its required amount; all test data rolled back.
Native cron74 remains active, nextcall 2026-11-25 15:00 UTC =18:30 Tehran, daily interval. No Telegram message sent during import. Carton mappings remain zero; actual carton attainment cannot be inferred without explicit units.
ERP target list shows 24 records; form confirms seven PZ products share one 2400-carton target.
Evidence: erp-import-verified.jpg, erp-target-group-form.jpg, erp-backup.jpg, test3-import-validation.jpg.
