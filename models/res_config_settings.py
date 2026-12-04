from datetime import datetime, timedelta, time

import pytz
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    crm_escalation_days = fields.Integer(
        string="Escalation Threshold",
        config_parameter="crm_followup_alerts.escalation_days",
        default=3,
    )

    crm_escalation_email = fields.Char(
        string="Additional Manager Email",
        config_parameter="crm_followup_alerts.escalation_email",
    )

    crm_reminder_time = fields.Float(
        string="Daily Reminder Time",
        config_parameter="crm_followup_alerts.reminder_time",
        default=9.0,
    )

    def set_values(self):
        super().set_values()

        for settings in self:
            cron = self.env.ref(
                "crm_followup_alerts.ir_cron_crm_followup_reminders",
                raise_if_not_found=False,
            )

            if not cron:
                continue

            # Use the configured user's timezone
            timezone_name = (
                self.env.user.tz or "Asia/Bangkok"
            )
            tz = pytz.timezone(timezone_name)

            # Convert float time to hours and minutes
            total_minutes = round(
                settings.crm_reminder_time * 60
            )
            if not 0 <= total_minutes < 1440:
                raise ValueError(
                    "Reminder time must be between 00:00 and 23:59"
                )

            hour, minute = divmod(total_minutes, 60)

            # Current time in selected timezone
            now_local = datetime.now(pytz.UTC).astimezone(tz)

            next_local = tz.localize(
                datetime.combine(
                    now_local.date(),
                    time(hour, minute),
                )
            )

            # If today's time passed, schedule tomorrow
            if next_local <= now_local:
                next_local = tz.localize(
                    datetime.combine(
                        now_local.date() + timedelta(days=1),
                        time(hour, minute),
                    )
                )

            # Odoo stores datetime in UTC
            next_utc = next_local.astimezone(
                pytz.UTC
            ).replace(tzinfo=None)

            cron.sudo().write({
                "interval_number": 1,
                "interval_type": "days",
                "nextcall": fields.Datetime.to_string(next_utc),
                "active": True,
            })
