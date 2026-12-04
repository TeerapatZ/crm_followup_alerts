# from odoo import http


# class CrmFollowupAlerts(http.Controller):
#     @http.route('/crm_followup_alerts/crm_followup_alerts', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/crm_followup_alerts/crm_followup_alerts/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('crm_followup_alerts.listing', {
#             'root': '/crm_followup_alerts/crm_followup_alerts',
#             'objects': http.request.env['crm_followup_alerts.crm_followup_alerts'].search([]),
#         })

#     @http.route('/crm_followup_alerts/crm_followup_alerts/objects/<model("crm_followup_alerts.crm_followup_alerts"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('crm_followup_alerts.object', {
#             'object': obj
#         })

