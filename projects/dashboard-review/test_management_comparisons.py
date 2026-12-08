"""Run without Odoo: extract and test the production arithmetic helpers."""
import ast
import unittest
from datetime import date, timedelta
from pathlib import Path

source = Path(__file__).resolve().parents[1] / 'farolin_sales_dashboard' / 'ai_analyzer.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
helpers = [node for node in tree.body if isinstance(node, ast.FunctionDef)
           and node.name.startswith('management_')]
namespace = {'timedelta': timedelta}
exec(compile(ast.Module(body=helpers, type_ignores=[]), str(source), 'exec'), namespace)
periods = namespace['management_periods']
change = namespace['management_change']
groups = namespace['management_groups']
reply = namespace['management_comparison_reply']
period_header = namespace['management_period_header']


class ManagementComparisonTests(unittest.TestCase):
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
