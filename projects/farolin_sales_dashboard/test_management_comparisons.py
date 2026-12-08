"""Run without Odoo: extract and test the production arithmetic helpers."""
import ast
import json
import unittest
from datetime import date, timedelta
from pathlib import Path

source = Path(__file__).resolve().parents[1] / 'farolin_sales_dashboard' / 'ai_analyzer.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
helpers = [node for node in tree.body if isinstance(node, ast.FunctionDef)
           and node.name.startswith('management_')]
namespace = {'timedelta': timedelta, 'json': json}
exec(compile(ast.Module(body=helpers, type_ignores=[]), str(source), 'exec'), namespace)
periods = namespace['management_periods']
change = namespace['management_change']
groups = namespace['management_groups']
reply = namespace['management_comparison_reply']
period_header = namespace['management_period_header']
report_facts = namespace['management_report_facts']


class ManagementComparisonTests(unittest.TestCase):
    def test_estimate_uses_three_complete_months_and_handles_year_boundary(self):
        window = namespace['management_estimate_period']
        self.assertEqual(window(date(2026, 11, 1)), (date(2026, 8, 1), date(2026, 10, 31)))
        self.assertEqual(window(date(2027, 1, 1)), (date(2026, 10, 1), date(2026, 12, 31)))

    def test_estimate_uses_net_weighted_carton_price_and_refuses_missing_data(self):
        estimate = namespace['management_amount_estimate']
        row = estimate(160832.54, 4820.5, 2400)
        self.assertEqual(row['status'], 'estimated')
        self.assertEqual(row['amount_aed'], 80074.29)
        self.assertAlmostEqual(row['aed_per_carton'], 160832.54 / 4820.5)
        for args, reason in [((100, 10, 300, 1), 'missing_conversion'),
                             ((100, 10, 300, 0, True), 'invalid_quantity'),
                             ((0, 0, 300), 'no_positive_history'),
                             ((-10, 10, 300), 'no_positive_history'),
                             ((100, 10, 0), 'zero_carton_target')]:
            self.assertEqual(estimate(*args)['reason'], reason)
            self.assertIsNone(estimate(*args)['amount_aed'])

    def test_estimated_amount_is_explicitly_distinct_from_approved_target(self):
        row = {'company': 'Test', 'product_group': 'PZ', 'actual_net_aed': 106414.09,
               'target_net_aed': 80074.29, 'amount_target_status': 'estimated',
               'amount_estimation': {'from': '2026-08-01', 'to': '2026-10-31'},
               'amount_attainment_pct': 132.8942, 'target_cartons': 2400,
               'actual_cartons': 3105.75, 'carton_attainment_pct': 129.40625,
               'unmapped_product_count': 0, 'scope_status': 'whole_group'}
        payload = {'current_period': {'from': '2026-11-01', 'to': '2026-11-25'},
                   'previous_period': {'from': '2026-10-01', 'to': '2026-10-25'},
                   'monthly_targets': {'groups': [row]}, 'total_comparison': change(120, 100),
                   'comparisons': {'city': [], 'salesperson': []},
                   'undelivered_orders': {'status': 'available', 'net_aed': 0}}
        text = report_facts(payload)
        self.assertIn('هدف مبلغ برآوردی: 80,074.29 AED', text)
        self.assertIn('تحقق نسبت به برآورد: 132.89٪', text)
        self.assertIn('2026-08-01 تا 2026-10-31', text)
        self.assertIn('هدف مبلغ مصوب نیست', text)

    def test_base_unit_label_is_not_rendered_as_cartons(self):
        row = {'company': 'Test', 'product_group': 'KH', 'actual_net_aed': 100,
               'target_net_aed': 200, 'amount_attainment_pct': 50, 'target_cartons': 300,
               'actual_cartons': 100, 'carton_attainment_pct': 100/3,
               'quantity_basis': 'product_unit', 'quantity_label': 'واحد کالا (Box)',
               'scope_status': 'whole_group'}
        payload = {'current_period': {'from': '2026-11-01', 'to': '2026-11-25'},
                   'previous_period': {'from': '2026-10-01', 'to': '2026-10-25'},
                   'monthly_targets': {'groups': [row]}, 'total_comparison': change(100, 90),
                   'comparisons': {'city': [], 'salesperson': []},
                   'undelivered_orders': {'status': 'available', 'net_aed': 0}}
        text = report_facts(payload)
        self.assertIn('300.00 واحد کالا (Box)', text)
        self.assertIn('100.00 واحد کالا (Box)', text)
        self.assertNotIn('کارتن', text)

    def test_actions_cannot_append_an_unvalidated_second_report(self):
        render = namespace['management_action_text']
        self.assertEqual(render(json.dumps({'actions': ['پیشنهاد اول', 'پیشنهاد دوم']})),
                         '- پیشنهاد اول\n- پیشنهاد دوم')
        for invalid in ('گزارش کامل', '[]', '{"actions":"report"}', '{"actions":[]}',
                        json.dumps({'actions': ['line1\nline2']}),
                        json.dumps({'actions': ['x' * 501]})):
            self.assertIn('قابل اعتبارسنجی نبود', render(invalid))

    def test_carton_target_survives_missing_conversion_and_missing_aed_target(self):
        row = {'company': 'Test', 'product_group': 'KH', 'actual_net_aed': 13777.41,
               'target_net_aed': None, 'amount_attainment_pct': None, 'target_cartons': 300,
               'actual_cartons': None, 'carton_attainment_pct': None,
               'unmapped_product_count': 7, 'scope_status': 'whole_group'}
        payload = {'current_period': {'from': '2026-11-01', 'to': '2026-11-25'},
                   'previous_period': {'from': '2026-10-01', 'to': '2026-10-25'},
                   'monthly_targets': {'groups': [row]}, 'total_comparison': change(120, 100),
                   'comparisons': {'city': [], 'salesperson': []},
                   'undelivered_orders': {'status': 'available', 'net_aed': 123217.17}}
        text = report_facts(payload)
        self.assertIn('تارگت مقدار: 300.00 کارتن', text)
        self.assertIn('تارگت مبلغ: تعریف نشده', text)
        self.assertIn('تبدیل واحد 7', text)
        self.assertNotIn('تارگت مقدار: تعریف نشده', text)
        row.update(actual_cartons=0, carton_attainment_pct=0, unmapped_product_count=0)
        text = report_facts(payload)
        self.assertIn('فروش واقعی: 0.00 کارتن؛ تحقق مقدار: 0.00٪', text)
        row.update(scope_status='filtered_actual_vs_full_group_target', carton_attainment_pct=None)
        self.assertIn('درصد تحقق نمایش داده نمی‌شود', report_facts(payload))

    def test_each_registered_target_is_rendered_independently(self):
        groups = [{'company': 'Test', 'product_group': name, 'actual_net_aed': 100,
                   'target_net_aed': None, 'amount_attainment_pct': None,
                   'target_cartons': target, 'actual_cartons': None,
                   'carton_attainment_pct': None, 'unmapped_product_count': 1,
                   'scope_status': 'whole_group'} for name, target in
                  [('PZ', 2400), ('KH', 300), ('Tart', 100), ('Cake', 450), ('Cracker', 500), ('Ben', 500)]]
        payload = {'current_period': {'from': '2026-11-01', 'to': '2026-11-25'},
                   'previous_period': {'from': '2026-10-01', 'to': '2026-10-25'},
                   'monthly_targets': {'groups': groups}, 'total_comparison': change(1, 0),
                   'comparisons': {'city': [], 'salesperson': []},
                   'undelivered_orders': {'status': 'access_unavailable', 'net_aed': None}}
        text = report_facts(payload)
        self.assertEqual(text.count('تارگت مقدار:'), 6)
        for target in (2400, 300, 100, 450, 500):
            self.assertIn(f'تارگت مقدار: {target:,.2f} کارتن', text)
        self.assertIn('مبنای قبلی صفر', text)
        self.assertIn('در دسترس نیست', text)

    def test_period_header_does_not_depend_on_generated_answer(self):
        text = period_header({'current_period': {'from': '2026-10-01', 'to': '2026-10-24'},
                              'previous_period': {'from': '2026-09-01', 'to': '2026-09-24'}})
        self.assertIn('2026-10-01 تا 2026-10-24', text)
        self.assertIn('2026-09-01 تا 2026-09-24', text)
        self.assertIn('AED', text)

    def test_customer_question_uses_customer_table_not_total(self):
        packet = {'current_period': {'from': '2026-11-01', 'to': '2026-11-24'},
                  'previous_period': {'from': '2026-10-01', 'to': '2026-10-24'},
                  'comparisons': {'customer': [{'label': 'Test Customer', **change(120, 100)}]}}
        text = reply(packet, 'خرید هر مشتری نسبت به ماه قبل همین روز چقدر تغییر کرده؟')
        self.assertIn('Test Customer | 120.00 | 100.00 | +20.00 | +20.00%', text)
        self.assertIn('2026-10-24', text)
        self.assertIsNone(reply(packet, 'چرا فروش مشتری افت کرده و چه پیشنهاد داری؟'))
        self.assertIsNone(reply(packet, 'درصد تحقق تارگت هر مشتری نسبت به ماه قبل چقدر است؟'))

    def test_same_day_not_full_previous_month(self):
        self.assertEqual(periods(date(2026, 11, 24)),
                         (date(2026, 11, 1), date(2026, 11, 24),
                          date(2026, 10, 1), date(2026, 10, 24)))

    def test_january_rollover(self):
        self.assertEqual(periods(date(2026, 1, 8))[2:], (date(2025, 12, 1), date(2025, 12, 8)))

    def test_leap_and_short_month(self):
        self.assertEqual(periods(date(2024, 3, 31))[3], date(2024, 2, 29))
        self.assertEqual(periods(date(2026, 3, 31))[3], date(2026, 2, 28))

    def test_first_day(self):
        self.assertEqual(periods(date(2026, 11, 1))[3], date(2026, 10, 1))

    def test_growth_and_decline(self):
        self.assertEqual(change(120, 100)['change_pct'], 20)
        self.assertEqual(change(75, 100)['change_pct'], -25)

    def test_zero_and_negative_base_not_fake_percentage(self):
        self.assertIsNone(change(100, 0)['change_pct'])
        self.assertEqual(change(0, 0)['comparison_status'], 'previous_zero')
        self.assertIsNone(change(10, -10)['change_pct'])
        self.assertEqual(change(10, -10)['change_aed'], 20)

    def test_full_outer_join_not_positional_or_top_n(self):
        rows = groups([{'id': '1', 'label': 'New', 'net': 20},
                       {'id': '2', 'label': 'Repeat', 'net': 120}],
                      [{'id': '3', 'label': 'Lost', 'net': 70},
                       {'id': '2', 'label': 'Repeat', 'net': 100}])
        by_name = {row['label']: row for row in rows}
        self.assertEqual(len(rows), 3)
        self.assertEqual(by_name['Lost']['change_pct'], -100)
        self.assertIsNone(by_name['New']['change_pct'])
        self.assertEqual(by_name['Repeat']['change_pct'], 20)
        self.assertEqual(sum(row['change_aed'] for row in rows), -30)


if __name__ == '__main__':
    unittest.main()
