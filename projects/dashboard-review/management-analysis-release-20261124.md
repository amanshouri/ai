# Sales management analysis — test3

Repository: adminfarolin/odoo19, branch test3.
Commit: 1d593b9751786f8cab30d3ebc51e2096b2ae9f2d.
Version: 19.0.1.2.3. Production was not changed.

The management agent now receives server-calculated month-to-date comparisons
against the same calendar day of the preceding month. A shorter preceding month
is clipped to its last day. January crosses into December correctly. Customer,
city, salesperson and category comparisons retain all groups from both periods.
Zero and negative previous-period bases do not produce an invented growth rate.
Direct per-customer/city/salesperson comparison questions return exact tables.
The selected-period total is explicitly separate from the comparison windows.

Undelivered order value is the untaxed, discounted value of the remaining physical
quantity of confirmed orders, including partially delivered orders. It excludes
services and down payments, converts at the order date, and describes the current
backlog rather than a historical month-end balance. Unsupported payment/month/tag
filters and unavailable read permission return unknown, not zero.

## Target setup

In Dashboards → Farolin Sales, administrators have two additional entries:

- Monthly Product Group Targets: company, first day of month, product category,
  full-month AED target and full-month carton target. Categories include their
  descendants. Overlapping parent/child targets for the same company/month are
  rejected, as are duplicate targets, negative targets and non-first-day dates.
- Product Carton Units: company, product variant and the existing unit representing
  exactly one carton of that product. Do not infer this from a unit's name alone.

The analyzer compares each configured target with posted net invoices less
refunds for that group in the reference month. Unmapped nonzero product quantities
make carton actuals unknown. Zero targets have no attainment percentage. Narrowing
dashboard filters preserves the filtered actual but withholds attainment against
a full-group target to avoid misleading percentages.

Target and carton configuration is administrator-editable; users with invoicing
access can read it. Both models have company record rules. Sales data aggregation
uses the current user's ORM access and company scope without sudo.

## Verification performed before the queued build

- Eight arithmetic/regression tests passed in the test3 Python runtime.
- Current/prior totals reconciled to complete customer/city/salesperson/category
  groupings. The October 1–24 versus September 1–24 test had both periods populated.
- All 69 customer rows were verified, including customers with zero current sales.
- Oman filter tested; exact city response used Muscat and the matching periods.
- Actual OpenAI call returned the five-part management analysis from test3 data.
- Module upgrade and XML/ACL loading succeeded on the test3 working container.
- Live target test checked real actuals, amount attainment, missing carton mapping,
  explicit factor-12 carton conversion, invalid dates, negative targets, filtered
  scope and zero targets. All test targets, mappings and temporary units rolled back.

The old test3 database has no November invoices. Its test values are not current
production results.

## Final browser verification — November 25, 2026

Resumed after the user's explicit pause. Both target and carton-unit menus loaded
without the previous connection problem. New target rows defaulted to November 1,
2026; the unsaved test row was discarded. No real targets or carton mappings were
entered, and production was not changed.

The dashboard date-to was set to October 24 and country to Oman. Opening agent chat
displayed those filters. The city comparison returned October 1–24 against September
1–24, Muscat current AED 0, previous AED 18,104.80, change -100%. A real AI follow-up
identified Al Ethyl Integrated Project with those same figures and periods. The
five-part management analysis returned the requested sections and explicitly
reported that monthly targets had not yet been configured.

Two follow-ups were published to test3:

- 1c8f14458b04c938bf2c466453f5fded2c5a23a3: corrected two UI disclosures to distinguish
  the original aggregate-only AI Analyzer from the management agent's approved
  customer/salesperson, target and backlog scope. Verified diff: two additions,
  two deletions in one file.
- cdaa7f40b0c09bab949523e2548b5b6de195404a: server-generated exact comparison-period
  headers for generated management answers and a standalone regression test file.

Latest build: Test Success. All nine regression tests ran successfully from
`/home/odoo/src/user/farolin_sales_dashboard/test_management_comparisons.py` in the
deployed test3 container. The final browser analysis showed both exact period
headers and the updated disclosure. No further release to erp is authorized by
this completed test3 task.

Evidence in this directory:

- management-chat-oman-followup-20261125.jpg
- management-nine-tests-20261125.jpg
- management-final-periods-test3-20261125.jpg
