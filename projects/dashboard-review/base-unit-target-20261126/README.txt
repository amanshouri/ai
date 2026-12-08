Completed on 2026-11-26 Tehran.
Production backup completed 19:16:11 UTC.
PR15: https://github.com/adminfarolin/odoo19/pull/15
Merge ee88ab397a89f45ca4d51d4c9565e13c8e41a5dc; module19.0.1.2.7.
22 local regression tests PASS. Native test3 six scenario integration PASS, temporary records rolled back.
Production21 carton report mappings cleared to empty uom_id. Existing21 rows retained; missing mappings also fall back to product.uom_id. All24 monthly target rows and existing target/menu labels unchanged. Product packaging, product base units and stock unchanged. Previous report mapping settings retained in server parameter farolin.sales.carton_units.before_base_fallback.20261126 for rollback.
Fresh ORM and dashboard UI verified six groups with quantity_basis=product_unit. November1-25: PZ24846Box vs2400=1035.25%, estimated AED10009.29. KH4167Box vs300=1389%, estimated AED744.86. Royal359 base quantities vs100=359%, estimated AED567.55. MeetJoy1497Pack vs450=332.67%, estimated AED1188.72. Mini144Units vs500=28.8%, estimated AED124.39. Ben0Units vs500=0%, no_positive_history so no AED estimate. Estimates use weighted net price over Aug1-Oct31 and are separate from approved targets.
Native build_farolin_daily_report generated real AI actions and validated two Telegram-sized parts, without sending a message. Cron74 active daily next2026-11-27 15UTC=18:30Tehran.
Production build Warning: update.log warnings in other modules (account.payment/check, accounting state selection, duplicate res.config.settings labels, calendar field constraint); module loaded and live regression checks passed.
Evidence: erp-applied.jpg, erp-blank-column.jpg, erp-telegram-preview.jpg, dashboard-output.txt, test3-six-scenarios.jpg, update-warnings.jpg.
