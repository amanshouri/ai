from datetime import datetime

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install')
class TestFarolinAttendance(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, login='farolin_attendance_test',
                                 groups='base.group_user')
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Attendance Test Employee',
            'user_id': cls.user.id,
            'company_id': cls.env.company.id,
        })
        cls.other_employee = cls.env['hr.employee'].create({
            'name': 'Other Attendance Employee',
            'company_id': cls.env.company.id,
        })

    def _attendance(self, employee=None, **values):
        return self.env['hr.attendance'].create({
            'employee_id': (employee or self.employee).id,
            'check_in': datetime(2026, 1, 5, 8),
            **values,
        })

    def test_status_follows_checkout(self):
        attendance = self._attendance()
        self.assertEqual(attendance.farolin_state, 'present')
        attendance.check_out = datetime(2026, 1, 5, 16)
        self.assertEqual(attendance.farolin_state, 'closed')

    def test_invalid_checkout(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._attendance(check_out=datetime(2026, 1, 5, 7))

    def test_overlapping_attendance(self):
        self._attendance(check_out=datetime(2026, 1, 5, 16))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._attendance(check_in=datetime(2026, 1, 5, 9),
                             check_out=datetime(2026, 1, 5, 10))

    def test_employee_access(self):
        own = self._attendance()
        other = self._attendance(employee=self.other_employee)
        visible = self.env['hr.attendance'].with_user(self.user).search([
            ('id', 'in', (own | other).ids),
        ])
        self.assertEqual(visible.ids, own.ids)
        with self.assertRaises(AccessError), self.cr.savepoint():
            own.with_user(self.user).write({'farolin_note': 'Unauthorized'})
