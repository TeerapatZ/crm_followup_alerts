# from odoo import models, fields, api


# class crm_followup_alerts(models.Model):
#     _name = 'crm_followup_alerts.crm_followup_alerts'
#     _description = 'crm_followup_alerts.crm_followup_alerts'

#     name = fields.Char()
#     value = fields.Integer()
#     value2 = fields.Float(compute="_value_pc", store=True)
#     description = fields.Text()
#
#     @api.depends('value')
#     def _value_pc(self):
#         for record in self:
#             record.value2 = float(record.value) / 100

