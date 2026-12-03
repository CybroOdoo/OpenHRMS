# -- coding: utf-8 --
###################################################################################
#    A part of Open HRMS Project <https://www.openhrms.com>
#
#    Cybrosys Technologies Pvt. Ltd.
#    Copyright (C) 2022-TODAY Cybrosys Technologies (<https://www.cybrosys.com>).
#    Author: Cybrosys (<https://www.cybrosys.com>)
#
#    This program is free software: you can modify
#    it under the terms of the GNU Affero General Public License (AGPL) as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
###################################################################################
import base64
from odoo import http, _
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.tools import consteq
from odoo.addons.portal.controllers.mail import _message_post_helper
from odoo.addons.portal.controllers.portal \
    import CustomerPortal, pager as portal_pager, get_records_pager


class CustomerPortal(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'verification_count' in counters:
            partner = request.env.user.partner_id
            employee_records = request.env['employee.verification'].sudo().search(
                ['&', ('state', '=', 'assign'), ('agency', '=', partner.id)])
            verification_count = len(employee_records)
            values['verification_count'] = verification_count
        return values

    @http.route(['/my/records', '/my/quotes/page/<int:page>'], type='http', auth="user", website=True)
    def portal_my_records(self, page=1, date_begin=None, date_end=None, sortby=None, **kw):
        partner = request.env.user.partner_id
        employee_records = request.env['employee.verification'].sudo().search(
            ['&', ('state', '=', 'assign'), ('agency', '=', partner.id)])
        varification_count = request.env['employee.verification'].sudo().search_count(
            ['&', ('state', '=', 'assign'), ('agency', '=', partner.id)])
        pager = portal_pager(
            url="/my/quotes",
            url_args={'date_begin': date_begin, 'date_end': date_end, 'sortby': sortby},
            total=varification_count,
            page=page,
            step=self._items_per_page
        )
        values = {
            'date': date_begin,
            'records': employee_records.sudo(),
            'page_name': 'employee',
            'pager': pager,
            # 'archive_groups': archive_groups,
            'default_url': '/my/quotes',
            # 'searchbar_sortings': searchbar_sortings,
            'sortby': sortby,
        }
        return request.render("employee_background.portal_my_records", values)

    @http.route(['/my/details/<int:order>'], type='http', auth="user", website=True)
    def portal_record_page(self, order=None, access_token=None, **kw):
        data = request.env['employee.verification'].sudo().browse(order)
        if not data.exists():
            return request.not_found()

        # Strictly allow ONLY the agency assigned to this verification, else 404
        if data.agency.id != request.env.user.partner_id.id:
            return request.not_found()

        values = {
            'page_name': 'employee_details',
            'records': data
        }

        return request.render("employee_background.portal_record_page", values)

    @http.route('/test/path', type='http', auth="user", website=True)
    def portal_order_report(self, **kw):
        employee_id = int(kw.get('employee_token', 0))
        employee = request.env['employee.verification'].sudo().browse(employee_id)
        if not employee.exists():
            return request.not_found()

        # Strictly allow ONLY the assigned agency to submit report
        if employee.agency.id != request.env.user.partner_id.id:
            return request.not_found()

        if kw.get('description') or kw.get('attachment', False):
            if kw.get('description'):
                employee.description_by_agency = kw['description']
            if kw.get('attachment', False):
                Attachments = request.env['ir.attachment']
                name = kw.get('attachment').filename
                file = kw.get('attachment')
                attachment = file.read()
                attachment_id = Attachments.sudo().create({
                    'name': name,
                    'store_fname': name,
                    'res_name': name,
                    'type': 'binary',
                    'res_model': 'employee.verification',
                    'res_id': employee.id,
                    'mimetype': 'image/jpeg',
                    'datas': base64.b64encode(attachment),
                })

                employee.agency_attachment_id = attachment_id
            employee.state = 'submit'
            values = {
                'page_name': 'employee_submit'
            }
            return request.render("employee_background.portal_record_completed", values)
        else:
            raise UserError(_("You need to Enter description or attact a file before submit."))
