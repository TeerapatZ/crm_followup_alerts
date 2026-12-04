from unittest.mock import patch

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "crm_followup_alerts")
class TestSummaryReport(TransactionCase):

    def setUp(self):
        super().setUp()
        self.sales = self.env["res.users"].create({
            "name": "Test Sales", "login": "test_sales_fu",
            "email": "sales@example.com",
        })
        self.env["ir.config_parameter"].sudo().set_param(
            "crm_followup_alerts.escalation_email", "manager@example.com"
        )

    def _log(self, event_type, n=1):
        for _ in range(n):
            self.env["crm.reminder.log"].create({
                "user_id": self.sales.id, "event_type": event_type,
            })

    def test_summary_counts(self):
        self._log("reminder_sent", 2)
        self._log("escalation_sent", 1)
        self._log("completed", 3)
        Mail = self.env["mail.mail"]
        before = Mail.search([("email_to", "ilike", "manager@example.com")])
        with patch.object(type(Mail), "send", lambda self, *a, **k: True):
            self.env["crm.reminder.log"]._cron_send_summary_report()
        new = Mail.search([("email_to", "ilike", "manager@example.com")]) - before
        self.assertEqual(len(new), 1)
        self.assertIn("<td>2</td><td>1</td><td>3</td>", new.body_html)

    def test_no_events_no_mail(self):
        Mail = self.env["mail.mail"]
        before = Mail.search_count([("email_to", "ilike", "manager@example.com")])
        self.env["crm.reminder.log"].search([]).unlink()
        with patch.object(type(Mail), "send", lambda self, *a, **k: True):
            self.env["crm.reminder.log"]._cron_send_summary_report()
        self.assertEqual(
            Mail.search_count([("email_to", "ilike", "manager@example.com")]), before
        )
