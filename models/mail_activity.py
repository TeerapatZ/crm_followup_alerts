
import logging
from html import escape
from email.utils import getaddresses

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class MailActivity(models.Model):
    _inherit = "mail.activity"

    @api.model
    def _cron_crm_followup_reminders(self):
        today = fields.Date.context_today(self)

        Config = self.env["ir.config_parameter"].sudo()
        Log = self.env["crm.reminder.log"].sudo()
        Mail = self.env["mail.mail"].sudo()

        # ==========================================
        # 1. Read Escalation Settings
        # ==========================================
        raw_days = Config.get_param(
            "crm_followup_alerts.escalation_days",
            "3"
        )

        try:
            escalation_days = max(1, int(raw_days))
        except (TypeError, ValueError):
            escalation_days = 3
            _logger.warning(
                "Invalid escalation threshold: %s",
                raw_days,
            )

        additional_email = (
            Config.get_param(
                "crm_followup_alerts.escalation_email",
                ""
            ) or ""
        ).strip()

        # ==========================================
        # 2. Find Due / Overdue CRM Activities
        # ==========================================
        activities = self.search([
            ("res_model", "=", "crm.lead"),
            ("date_deadline", "<=", today),
        ])

        for activity in activities:
            salesperson = activity.user_id

            lead = self.env["crm.lead"].browse(
                activity.res_id
            ).exists()

            if not lead:
                continue

            overdue_days = (
                today - activity.date_deadline
            ).days

            summary = escape(
                activity.summary or "Activity"
            )
            lead_name = escape(
                lead.name or ""
            )
            salesperson_name = escape(
                salesperson.name or ""
            )
            due_date = str(
                activity.date_deadline
            )

            # ======================================
            # 3. Salesperson Reminder
            # ======================================
            reminder_exists = Log.search_count([
                ("activity_id", "=", activity.id),
                ("event_type", "=", "reminder_sent"),
                ("event_date", "=", today),
            ])

            if (
                not reminder_exists
                and salesperson.email
            ):
                reminder_mail = Mail.create({
                    "subject": (
                        "CRM Follow-up Reminder: "
                        f"{activity.summary or 'Activity'}"
                    ),
                    "email_to": salesperson.email,
                    "body_html": f"""
                        <p>Hello {salesperson_name},</p>

                        <p>
                            You have a CRM activity
                            that is due or overdue.
                        </p>

                        <p>
                            <strong>Lead:</strong>
                            {lead_name}<br/>

                            <strong>Activity:</strong>
                            {summary}<br/>

                            <strong>Due Date:</strong>
                            {due_date}
                        </p>
                    """,
                })

                reminder_mail.send(
                    raise_exception=False
                )

                if reminder_mail.state == "sent":
                    Log.create({
                        "activity_id": activity.id,
                        "user_id": salesperson.id,
                        "event_type": "reminder_sent",
                        "event_date": today,
                    })

                    _logger.info(
                        "Reminder sent: activity %s",
                        activity.id,
                    )
                else:
                    _logger.warning(
                        "Reminder failed: activity %s",
                        activity.id,
                    )

            # ======================================
            # 4. Manager Escalation Threshold
            # ======================================
            if overdue_days < escalation_days:
                continue

            # Prevent duplicate escalation
            # across ALL previous dates
            escalation_exists = Log.search_count([
                ("activity_id", "=", activity.id),
                ("event_type", "=", "escalation_sent"),
            ])

            if escalation_exists:
                _logger.info(
                    "Escalation already sent: activity %s",
                    activity.id,
                )
                continue

            # ======================================
            # 5. Find Responsible Sales Team Leader
            # ======================================
            team = lead.team_id
            team_leader = team.user_id if team else False

            manager_emails = []

            if team_leader and team_leader.active:
                if team_leader.email:
                    manager_emails.append(
                        team_leader.email.strip()
                    )

            # Additional Manager Email from Settings
            if additional_email:
                manager_emails.append(
                    additional_email
                )

            # Remove duplicate email addresses
            # and ignore empty addresses
            parsed_emails = getaddresses(
                manager_emails
            )

            unique_emails = []
            seen_emails = set()

            for _, email_address in parsed_emails:
                email_address = email_address.strip()
                email_key = email_address.lower()

                if not email_address:
                    continue

                if email_key in seen_emails:
                    continue

                seen_emails.add(email_key)
                unique_emails.append(email_address)

            if not unique_emails:
                _logger.warning(
                    "No manager email found for "
                    "activity %s, lead %s",
                    activity.id,
                    lead.id,
                )
                continue

            # ======================================
            # 6. Send Manager Escalation
            # ======================================
            team_name = escape(
                team.name if team else "No Sales Team"
            )

            leader_name = escape(
                team_leader.name
                if team_leader
                else "Not Assigned"
            )

            escalation_mail = Mail.create({
                "subject": (
                    "CRM Escalation: "
                    f"{activity.summary or 'Activity'} "
                    f"({overdue_days} days overdue)"
                ),
                "email_to": ",".join(unique_emails),
                "body_html": f"""
                    <p>Dear Sales Manager,</p>

                    <p>
                        A CRM activity has exceeded
                        the escalation threshold.
                    </p>

                    <p>
                        <strong>Lead:</strong>
                        {lead_name}<br/>

                        <strong>Activity:</strong>
                        {summary}<br/>

                        <strong>Salesperson:</strong>
                        {salesperson_name}<br/>

                        <strong>Sales Team:</strong>
                        {team_name}<br/>

                        <strong>Team Leader:</strong>
                        {leader_name}<br/>

                        <strong>Due Date:</strong>
                        {due_date}<br/>

                        <strong>Overdue Days:</strong>
                        {overdue_days}<br/>

                        <strong>Threshold:</strong>
                        {escalation_days} days
                    </p>

                    <p>
                        Please review this overdue
                        activity and take the
                        necessary action.
                    </p>
                """,
            })

            escalation_mail.send(
                raise_exception=False
            )

            if escalation_mail.state == "sent":
                Log.create({
                    "activity_id": activity.id,
                    "user_id": salesperson.id,
                    "event_type": "escalation_sent",
                    "event_date": today,
                })

                _logger.info(
                    "Escalation sent: activity %s "
                    "to %s",
                    activity.id,
                    unique_emails,
                )
            else:
                _logger.warning(
                    "Escalation failed: activity %s",
                    activity.id,
                )
