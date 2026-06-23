# -*- coding: utf-8 -*-
# DISABLED: The purchase.order.make.alternative model does not exist in Odoo 19
# The wizard import is commented out to prevent TypeError during module loading.
#
# Odoo 19 uses purchase.requisition.create.alternative via purchase_requisition.
from . import purchase_requisition_create_alternative
from . import crm_lead_stage_request_wizard
from . import crm_mukayese_sync_reason_wizard
from . import crm_lead_alternative_product_note_wizard
