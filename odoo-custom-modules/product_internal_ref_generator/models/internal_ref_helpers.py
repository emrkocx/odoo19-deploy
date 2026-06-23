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
from odoo.exceptions import ValidationError

_TR_TRANSLATION_MAP = str.maketrans({
    'Ç': 'C',
    'Ş': 'S',
    'Ğ': 'G',
    'İ': 'I',
    'Ö': 'O',
    'Ü': 'U',
    'ç': 'C',
    'ş': 'S',
    'ğ': 'G',
    'ı': 'I',
    'i': 'I',
    'ö': 'O',
    'ü': 'U',
})

_BRAND_FIELD_CANDIDATES = (
    'feed_brand_id',
    'feed_brand',
    'brand_id',
    'product_brand_id',
    'brand',
    'product_brand',
    'brand_name',
    'x_brand',
    'x_brand_id',
)


def _extract_brand_name(record):
    """Return the first matching brand name from known brand fields."""
    for field_name in _BRAND_FIELD_CANDIDATES:
        if field_name not in record._fields:
            continue
        value = record[field_name]
        if not value:
            continue
        if hasattr(value, 'code') and value.code:
            return value.code
        if hasattr(value, 'name') and value.name:
            return value.name
        if hasattr(value, 'display_name') and value.display_name:
            return value.display_name
        if isinstance(value, str):
            return value
    return ''


def _normalize_brand_2(brand_name):
    normalized = brand_name.translate(_TR_TRANSLATION_MAP)
    normalized = ''.join(normalized.split()).upper()
    normalized = ''.join(ch for ch in normalized if ch.isalnum())
    if len(normalized) < 2:
        raise ValidationError('Brand name must contain at least 2 letters/characters.')
    return normalized[:2]


def _get_category_code(record):
    category_code = ''
    if record.categ_id and 'category_code' in record.categ_id._fields:
        category_code = (record.categ_id.category_code or '').strip()
    if not category_code:
        raise ValidationError('Product category code is required to generate internal reference.')
    if len(category_code) != 2 or not category_code.isdigit():
        raise ValidationError('Category code must be a 2-digit value (e.g. 24).')
    return category_code


def _get_brand_2(record):
    brand_name = _extract_brand_name(record)
    if not brand_name and record._name == 'product.product':
        brand_name = _extract_brand_name(record.product_tmpl_id)
    if not brand_name:
        raise ValidationError('Brand is required to generate internal reference.')
    return _normalize_brand_2(brand_name)


def ensure_brand_required(record):
    """Validate that a brand exists on the record/template when brand fields are present."""
    brand_field_exists = any(field_name in record._fields for field_name in _BRAND_FIELD_CANDIDATES)
    if not brand_field_exists and record._name == 'product.product':
        brand_field_exists = any(
            field_name in record.product_tmpl_id._fields for field_name in _BRAND_FIELD_CANDIDATES
        )
    if brand_field_exists:
        _get_brand_2(record)


def build_internal_ref(record):
    """Build the internal reference for product.template or product.product."""
    category_code = _get_category_code(record)
    brand_2 = _get_brand_2(record)
    key = category_code
    sequence_number = record.env['product.internal.ref.counter'].sudo().next_number(key)
    return '%s%s%04d' % (brand_2, category_code, sequence_number)
