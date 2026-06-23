# -*- coding: utf-8 -*-
###############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2025-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Ammu Raj (odoo@cybrosys.com)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
###############################################################################
from odoo import api, fields, models


class ProductInternalRefCounter(models.Model):
    _name = 'product.internal.ref.counter'
    _description = 'Product Internal Reference Counter'

    key = fields.Char(required=True, index=True)
    next_number = fields.Integer(default=1)

    _sql_constraints = [
        ('product_internal_ref_counter_key_uniq', 'unique(key)', 'Key must be unique.'),
    ]

    def init(self):
        """Ensure schema is compatible during upgrades."""
        self.env.cr.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name=%s",
            (self._table,),
        )
        columns = {row[0] for row in self.env.cr.fetchall()}
        if 'next_number' not in columns and self.env.cr:
            self.env.cr.execute(
                "ALTER TABLE %s ADD COLUMN next_number integer DEFAULT 1" % self._table
            )

    @api.model
    def next_number(self, key):
        """Atomically fetch and increment sequence for the given key."""
        if not key:
            key = 'GEN-NB'
        self.env.cr.execute(
            "INSERT INTO product_internal_ref_counter "
            "(key, next_number, create_uid, create_date, write_uid, write_date) "
            "VALUES (%s, %s, %s, NOW() AT TIME ZONE 'UTC', %s, NOW() AT TIME ZONE 'UTC') "
            "ON CONFLICT (key) DO UPDATE SET "
            "next_number = product_internal_ref_counter.next_number + 1, "
            "write_uid = EXCLUDED.write_uid, "
            "write_date = EXCLUDED.write_date "
            "RETURNING next_number",
            (key, 2, self.env.uid, self.env.uid),
        )
        row = self.env.cr.fetchone()
        return max(row[0] - 1, 1)
