from odoo import models


class MailActivityCompleted(models.Model):
    _inherit = "mail.activity"

    def _action_done(self, feedback=False, attachment_ids=None):
        # Collect before super(): the activities are deleted when marked done.
        vals = [
            {"user_id": act.user_id.id, "event_type": "completed"}
            for act in self
            if act.res_model == "crm.lead" and act.user_id
        ]
        result = super()._action_done(
            feedback=feedback, attachment_ids=attachment_ids
        )
        if vals:
            self.env["crm.reminder.log"].sudo().create(vals)
        return result
