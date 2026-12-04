from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import TransactionCase, tagged


def _fake_send(records, *args, **kwargs):
    """Pretend SMTP accepted the mail (the cron only logs when state == 'sent')."""
    records.write({"state": "sent"})
    return True


@tagged("post_install", "-at_install", "crm_followup_alerts")
class TestFollowupReminders(TransactionCase):

    def setUp(self):
        super().setUp()
        Users = self.env["res.users"]
        self.sales = Users.create({
            "name": "UT Sales", "login": "ut_sales_fu", "email": "ut.sales@example.com",
        })
        self.leader = Users.create({
            "name": "UT Leader", "login": "ut_leader_fu", "email": "ut.leader@example.com",
        })
        self.team = self.env["crm.team"].create({
            "name": "UT Team", "user_id": self.leader.id,
        })
        self.lead = self.env["crm.lead"].create({
            "name": "UT Lead", "type": "opportunity",
            "user_id": self.sales.id, "team_id": self.team.id,
        })
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("crm_followup_alerts.escalation_days", "3")
        params.set_param("crm_followup_alerts.escalation_email", "")
        self.today = fields.Date.context_today(self.env["mail.activity"])
        self.Log = self.env["crm.reminder.log"]
        self.Mail = self.env["mail.mail"]

    # ------------------------------------------------------------------ helpers
    def _activity(self, days_overdue, summary="UT Call"):
        return self.lead.activity_schedule(
            "mail.mail_activity_data_call",
            date_deadline=self.today - timedelta(days=days_overdue),
            summary=summary,
            user_id=self.sales.id,
        )

    def _run_cron(self):
        with patch.object(type(self.Mail), "send", _fake_send):
            self.env["mail.activity"]._cron_crm_followup_reminders()

    def _logs(self, activity, event_type):
        return self.Log.search([
            ("activity_id", "=", activity.id), ("event_type", "=", event_type),
        ])

    # -------------------------------------------------------------------- tests
    def test_reminder_sent_for_overdue_activity(self):
        act = self._activity(1, "UT reminder")
        self._run_cron()
        self.assertEqual(len(self._logs(act, "reminder_sent")), 1)
        mail = self.Mail.search([
            ("email_to", "=", "ut.sales@example.com"),
            ("subject", "ilike", "UT reminder"),
        ])
        self.assertEqual(len(mail), 1)
        self.assertIn("UT Lead", mail.body_html)

    def test_reminder_sent_for_activity_due_today(self):
        act = self._activity(0)
        self._run_cron()
        self.assertEqual(len(self._logs(act, "reminder_sent")), 1)

    def test_future_activity_not_notified(self):
        act = self._activity(-3)
        self._run_cron()
        self.assertFalse(self._logs(act, "reminder_sent"))
        self.assertFalse(self._logs(act, "escalation_sent"))

    def test_no_duplicate_reminder_same_day(self):
        act = self._activity(1)
        self._run_cron()
        self._run_cron()
        self.assertEqual(len(self._logs(act, "reminder_sent")), 1)

    def test_no_escalation_below_threshold(self):
        act = self._activity(2)  # threshold is 3 days
        self._run_cron()
        self.assertEqual(len(self._logs(act, "reminder_sent")), 1)
        self.assertFalse(self._logs(act, "escalation_sent"))

    def test_escalation_added_without_replacing_reminder(self):
        act = self._activity(5, "UT escalate")
        self._run_cron()
        # salesperson still gets the reminder ...
        self.assertEqual(len(self._logs(act, "reminder_sent")), 1)
        # ... and the team leader additionally gets the escalation
        self.assertEqual(len(self._logs(act, "escalation_sent")), 1)
        esc = self.Mail.search([
            ("email_to", "ilike", "ut.leader@example.com"),
            ("subject", "ilike", "UT escalate"),
        ])
        self.assertEqual(len(esc), 1)

    def test_no_duplicate_escalation(self):
        act = self._activity(5)
        self._run_cron()
        self._run_cron()
        self.assertEqual(len(self._logs(act, "escalation_sent")), 1)

    def test_completed_event_logged_when_activity_done(self):
        act = self._activity(1)
        act.action_feedback(feedback="done")
        done = self.Log.search([
            ("user_id", "=", self.sales.id), ("event_type", "=", "completed"),
        ])
        self.assertEqual(len(done), 1)
