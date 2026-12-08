FAROLIN BRIEF SALES REPORT — review build, not installed

Target repository: adminfarolin/odoo19
Target branch/environment: test3 ONLY
Module folder: ../farolin_sales_dashboard
Production erp: out of scope

Basis agreed with user: posted customer invoices less posted customer credit notes, AED.
Amounts are converted at each invoice date using Odoo currency rates. No sudo or raw SQL.
The report respects the user's allowed companies, model access rights, and record rules.
Default period: current calendar year through today. Dates can be changed.

Measures:
Gross: tax-exclusive amount before line discount, using Odoo tax calculation.
Net: signed untaxed invoice-line subtotal.
Discount: Gross minus Net.
Weighted discount percent: total Discount / total Gross; zero if denominator is zero.
Taxed: signed tax-inclusive invoice-line total.
Quantity: signed quantity in each product's default unit of measure.
Counts: distinct commercial customers, invoice/credit documents, product variants,
        cities, invoice salespeople, and invoice sales teams.
Credit note counts are also shown separately.

Interaction:
Click any bar or month to add/remove a filter. All panels and KPIs reload together.
Multiple values of the same filter use OR; different filter dimensions use AND.
Dropdowns permit selection of additional values, even after a chart has been filtered.
Clear filters clears dimension filters and retains the chosen date range.
Amount/quantity switch affects breakdowns; monthly trends keep their named measures.

Differences from screenshot:
Customer grade has not been mapped to a real database field. Customer tags are shown
explicitly as overlapping/non-additive segments instead, without claiming they are grades.
Country/city breakdowns use the invoice contact's current address, not historical shipping.
No geographic bubble map is fabricated without verified coordinates.
Breakdowns are clickable horizontal bars, including team and customer tags.
Month panels initially use clickable bars rather than line charts.
The module adds a dedicated Farolin Dashboards app/menu, separate from spreadsheet
dashboards. This avoids overwriting the standard Sales dashboard.

Still required before release:
Review a sample of actual invoices, credit notes, tax-included and multi-currency lines.
Install and test Owl templates, ORM methods, access rules, filter races, and charts on test3.
Confirm acceptable performance on the actual invoice-line volume; the initial server
implementation aggregates readable lines in Python and should be benchmarked.
The full Odoo server and Enterprise frontend are not available locally.
Only local syntax/structure and isolated accounting/aggregation tests can run here.

No repository commit, push, server installation, or production change has been made.
