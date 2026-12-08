"""Image layout invariants without an Odoo installation or network."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('report_images', Path(__file__).with_name('telegram_images.py'))
images = importlib.util.module_from_spec(spec)
spec.loader.exec_module(images)


class ReportImageTests(unittest.TestCase):
    def payload(self):
        return {'current_period': {'from': '2026-11-01', 'to': '2026-11-26'},
                'previous_period': {'from': '2026-10-01', 'to': '2026-10-26'},
                'total_comparison': {'current_net_aed': 100, 'change_pct': 25},
                'undelivered_orders': {'status': 'available', 'net_aed': 200},
                'monthly_targets': {'groups': []},
                'comparisons': {'city': [], 'salesperson': []}}

    def test_bundled_iransans_is_embedded_without_external_font_loading(self):
        css = images.report_font_css()
        self.assertIn('font-family:FarolinIRANSans', css)
        self.assertIn('data:font/ttf;base64,', css)
        self.assertNotIn('file:', css)
        self.assertNotIn('https:', css)
        self.assertIn('font-family:FarolinIRANSans,', images.report_image_pages(self.payload())[0])

    def test_labels_and_actions_are_escaped_and_no_external_resources(self):
        payload = self.payload()
        payload['comparisons']['city'] = [dict(label='<img src="https://bad.example/x">',
            current_net_aed=10, previous_net_aed=0, change_aed=10,
            change_pct=None, comparison_status='previous_zero')]
        pages = images.report_image_pages(payload, '<script>bad</script>', '<iframe>')
        html = ''.join(pages)
        self.assertNotIn('<script>', html)
        self.assertNotIn('<img', html)
        self.assertNotIn('<iframe>', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertIn('مبنای صفر', html)
        self.assertIn('2026-10-01 → 2026-10-26', html)

    def test_pagination_preserves_every_row_and_input(self):
        payload = self.payload()
        payload['comparisons']['city'] = [dict(label=f'CITY_{i:03d}_END', current_net_aed=i,
            previous_net_aed=1, change_aed=i-1, change_pct=(i-1)*100,
            comparison_status='comparable') for i in range(47)]
        before = copy.deepcopy(payload)
        pages = images.report_image_pages(payload)
        self.assertEqual(len(pages), 5)
        for row in payload['comparisons']['city']:
            self.assertEqual(''.join(pages).count(row['label']), 1)
        self.assertEqual(payload, before)

    def test_attainment_is_not_shown_as_signed_growth(self):
        payload = self.payload()
        payload['monthly_targets']['groups'] = [dict(product_group='TEST', quantity_label='واحد کالا',
            actual_cartons=50, target_cartons=100, carton_attainment_pct=50,
            actual_net_aed=80, target_net_aed=160, amount_attainment_pct=50,
            amount_target_status='estimated', amount_estimation={'from': '2026-08-01', 'to': '2026-10-31'})]
        html = images.report_image_pages(payload)[0]
        self.assertIn('50.00%', html)
        self.assertNotIn('+50.00%', html)
        self.assertIn('هدف مبلغ برآوردی، هدف مصوب نیست', html)


if __name__ == '__main__':
    unittest.main()
