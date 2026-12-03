# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2026-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Cybrosys Techno Solutions(<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#############################################################################
from werkzeug.exceptions import NotFound
from odoo import fields, http
from odoo.addons.portal.controllers.portal import CustomerPortal, \
    pager as portal_pager
from odoo.exceptions import AccessError, UserError
from odoo.http import request


class UserPortal(CustomerPortal):
    """Creates the class Customer Portal to manage the controllers related to
    this module"""

    def _prepare_portal_counter_values(self, counter):
        """Prepare portal counter values for verification requests assigned to
        the logged-in partner agency."""
        if counter == 'verification_count':
            partner = request.env.user.partner_id
            return 'employee.verification', [('state', '=', 'assign'), ('agency_id', '=', partner.id)], 'sudo'
        return super()._prepare_portal_counter_values(counter)

    def _prepare_home_portal_values(self, counters):
        """Inherit the method _prepare_home_portal_values to add the
        verification_count into the values"""
        values = super()._prepare_home_portal_values(counters)
        if 'verification_count' in counters:
            partner = request.env.user.partner_id
            employee_records = request.env[
                'employee.verification'].sudo().search(
                ['&', ('state', '=', 'assign'), ('agency_id', '=', partner.id)])
            verification_count = len(employee_records)
            values['verification_count'] = verification_count
        return values

    @http.route(['/my/records', '/my/records/page/<int:page>'], type='http',
                auth="user", website=True)
    def portal_my_records(self, page=1, date_begin=None, date_end=None,
                          sortby=None):
        """Method portal_my_records to return the employee verification records
        assigned for the current agency"""
        partner = request.env.user.partner_id
        domain = [('state', '=', 'assign'), ('agency_id', '=', partner.id)]
        verification_count = request.env[
            'employee.verification'].sudo().search_count(domain)
        pager = portal_pager(
            url="/my/records",
            url_args={'date_begin': date_begin, 'date_end': date_end,
                      'sortby': sortby},
            total=verification_count,
            page=page,
            step=self._items_per_page)
        employee_records = request.env['employee.verification'].sudo().search(
            domain,
            order='id desc',
            limit=self._items_per_page,
            offset=pager['offset'])
        values = {
            'date': date_begin,
            'records': employee_records,
            'page_name': 'employee',
            'pager': pager,
            'default_url': '/my/records',
            'sortby': sortby,
        }
        return request.render("employee_background.portal_my_records", values)

    @http.route(['/my/details/<int:order>'], type='http', auth="user",
                website=True)
    def portal_record_page(self, order=None):
        """Method portal_record_page to return the current employee
        verification record"""
        data = request.env['employee.verification'].sudo().browse(order)
        partner = request.env.user.partner_id
        if not data.exists() or data.agency_id != partner:
            raise NotFound()
        values = {
            'page_name': 'employee_details',
            'records': data,
            'submit_url': '/my/verification/submit',
        }
        return request.render("employee_background.portal_record_page", values)

    @http.route(['/my/verification/submit', '/my/records/submit'],
                type='http', auth="user", website=True, methods=['POST'],
                csrf=True)
    def portal_order_report(self, **kw):
        """Method portal_order_report to process agency submission when the
        background verification has been completed for the employee candidate."""
        employee = request.env['employee.verification'].sudo().browse(
            int(kw['employee_token']))
        partner = request.env.user.partner_id
        if not employee.exists() or employee.agency_id != partner:
            raise NotFound()
        if kw.get('description') or kw.get('attachment', False):
            if kw.get('description'):
                employee.description_by_agency = kw['description']
            if kw.get('attachment', False):
                attachments = request.env['ir.attachment']
                name = kw.get('attachment').filename
                file = kw.get('attachment')
                attachment = file.read()
                attachment_id = attachments.sudo().create({
                    'name': name,
                    'type': 'binary',
                    'raw': attachment,
                    'res_model': 'employee.verification',
                    'res_id': employee.id,
                })
                employee.agency_attachment_ids = [
                    fields.Command.link(attachment_id.id)]
            employee.state = 'submit'
            values = {
                'page_name': 'employee_submit',
            }
            return request.render("employee_background.portal_record_completed",
                                  values)
        raise UserError(
            request.env._("You need to enter a description or attach a file before submitting."))
