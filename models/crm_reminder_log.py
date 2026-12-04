from datetime import timedelta
from email.utils import getaddresses
from html import escape

from odoo import api, fields, models


class CrmReminderLog(models.Model):
    _name = "crm.reminder.log"
    _description = "CRM Reminder Log"
    _order = "create_date desc"

    # Not required + set null: when an activity is marked done Odoo deletes it,
    # and the log rows must survive so the Summary Report can still count them.
    activity_id = fields.Many2one(
        "mail.activity",
        string="Activity",
        ondelete="set null",
    )

    user_id = fields.Many2one(
        "res.users",
        string="Salesperson",
        required=True,
    )

    event_type = fields.Selection(
        [
            ("reminder_sent", "Reminder Sent"),
            ("escalated", "Escalated (Legacy)"),
            ("escalation_sent", "Escalation Sent"),
            ("completed", "Completed"),
        ],
        string="Event Type",
        required=True,
    )

    event_date = fields.Date(
        string="Event Date",
        required=True,
        default=fields.Date.context_today,
    )

    # ------------------------------------------------------------------
    # Summary Report (every 2 weeks)
    # ------------------------------------------------------------------
    @api.model
    def _get_summary_recipient_emails(self):
        """Team leaders of all sales teams + the additional manager email."""
        emails = [
            u.email.strip()
            for u in self.env["crm.team"].sudo().search([]).mapped("user_id")
            if u.active and u.email
        ]
        extra = (
            self.env["ir.config_parameter"].sudo().get_param(
                "crm_followup_alerts.escalation_email", ""
            ) or ""
        ).strip()
        if extra:
            emails.append(extra)

        unique, seen = [], set()
        for _, address in getaddresses(emails):
            address = address.strip()
            if address and address.lower() not in seen:
                seen.add(address.lower())
                unique.append(address)
        return unique

    @api.model
    def _cron_send_summary_report(self):
        today = fields.Date.context_today(self)
        since = today - timedelta(days=14)

        rows = self.sudo()._read_group(
            [("event_date", ">", since)],
            groupby=["user_id", "event_type"],
            aggregates=["__count"],
        )

        summary = {}
        for user, event_type, count in rows:
            counts = summary.setdefault(user, {
                "reminder_sent": 0, "escalated": 0, "completed": 0,
            })
            if event_type == "reminder_sent":
                counts["reminder_sent"] += count
            elif event_type in ("escalation_sent", "escalated"):
                counts["escalated"] += count
            elif event_type == "completed":
                counts["completed"] += count

        if not summary:
            return

        recipients = self._get_summary_recipient_emails()
        if not recipients:
            return

        table_rows = "".join(
            "<tr><td>%s</td><td>%d</td><td>%d</td><td>%d</td></tr>" % (
                escape(user.name or "Unassigned"),
                counts["reminder_sent"],
                counts["escalated"],
                counts["completed"],
            )
            for user, counts in sorted(
                summary.items(), key=lambda kv: kv[0].name or ""
            )
        )
        body = (
            "<p>CRM follow-up summary for %s to %s</p>"
            "<table border='1' cellpadding='6' style='border-collapse:collapse'>"
            "<tr><th>Salesperson</th><th>Reminders sent</th>"
            "<th>Escalations</th><th>Completed</th></tr>%s</table>"
        ) % (since + timedelta(days=1), today, table_rows)

        mail = self.env["mail.mail"].sudo().create({
            "subject": "CRM Follow-up Summary (last 14 days)",
            "email_to": ",".join(recipients),
            "body_html": body,
        })
        mail.send(raise_exception=False)
