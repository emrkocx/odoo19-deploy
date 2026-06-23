from odoo.tests import Form
from odoo.tests.common import tagged

from odoo.addons.purchase_requisition.tests.common import TestPurchaseRequisitionCommon


@tagged("post_install", "-at_install")
class TestPurchaseCompareTotalOnly(TestPurchaseRequisitionCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].sudo().set_param(
            "purchase_compare_total_only.enabled", "1"
        )
        cls.env["ir.config_parameter"].sudo().set_param(
            "purchase_compare_total_only.highlight_unit_price", "1"
        )
        cls.tax_20 = cls.env["account.tax"].create({
            "name": "Purchase Tax 20",
            "amount_type": "percent",
            "amount": 20.0,
            "type_tax_use": "purchase",
        })

    def _create_po_with_line(self, partner, qty, price_unit, tax=False):
        po = self.env["purchase.order"].create({"partner_id": partner.id})
        po_form = Form(po)
        with po_form.order_line.new() as line:
            line.product_id = self.product_09
            line.product_qty = qty
            line.price_unit = price_unit
            if tax:
                line.taxes_id.add(self.tax_20)
        return po_form.save()

    def test_best_line_uses_tax_included_total(self):
        orig_po = self._create_po_with_line(self.res_partner_1, 1000.0, 1.0, tax=False)
        action = orig_po.action_create_alternative()
        alt_wizard = Form(self.env["purchase.requisition.create.alternative"].with_context(**action["context"]))
        alt_wizard.partner_ids = self.res_partner_1
        alt_wizard.copy_products = True
        alt_wizard = alt_wizard.save()
        alt_wizard.action_create_alternative()
        alt_po = orig_po.alternative_po_ids - orig_po

        orig_po.order_line.write({"taxes_id": [(6, 0, self.tax_20.ids)]})
        alt_po.order_line.write({"product_qty": 100.0, "price_unit": 9.0, "taxes_id": [(5, 0, 0)]})

        best_total_ids, best_date_ids, best_price_unit_ids = orig_po.get_tender_best_lines()
        self.assertEqual(best_total_ids, alt_po.order_line.ids)
        self.assertTrue(best_date_ids)
        self.assertFalse(best_price_unit_ids)

    def test_compare_action_passes_renderer_flags(self):
        po = self._create_po_with_line(self.res_partner_1, 10.0, 5.0)
        action = po.action_compare_alternative_lines()
        self.assertTrue(action["context"]["compare_total_only_enabled"])
        self.assertTrue(action["context"]["compare_total_only_highlight_unit_price"])
