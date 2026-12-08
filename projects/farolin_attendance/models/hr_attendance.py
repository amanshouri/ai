from odoo import api, fields, models


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    farolin_note = fields.Text(string='Attendance Note', tracking=True)
    farolin_state = fields.Selection(
        [('present', 'Present'), ('closed', 'Checked Out')],
        string='Attendance Status',
        compute='_compute_farolin_state',
        store=True,
        index=True,
    )

    @api.depends('check_out')
    def _compute_farolin_state(self):
        for attendance in self:
            attendance.farolin_state = 'closed' if attendance.check_out else 'present'
