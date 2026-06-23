from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestCrmCleanSetup(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.lead = cls.env["crm.lead"]
        cls.lead._crm_clean_setup_refresh_configuration()
        cls.partner = cls.env["res.partner"].create({
            "name": "Test Customer",
            "phone": "+90 555 000 00 00",
            "child_ids": [(
                0, 0,
                {
                    "name": "Test Contact",
                    "type": "contact",
                    "email": "contact@test.example",
                    "phone": "+90 555 111 11 11",
                }
            )],
        })
        cls.product = cls.env["product.product"].create({
            "name": "CRM Test Product",
            "list_price": 100.0,
        })

    def test_01_stages_and_sources_exist(self):
        stage_names = self.env["crm.stage"].search([("team_ids", "=", False)], order="sequence").mapped("name")
        self.assertIn("Yeni Lead", stage_names)
        self.assertIn("Kazanıldı", stage_names)
        self.assertIn("Kaybedildi", stage_names)
        won_stage = self.env["crm.stage"].search([("name", "=", "Kazanıldı")], limit=1)
        lost_stage = self.env["crm.stage"].search([("name", "=", "Kaybedildi")], limit=1)
        self.assertTrue(won_stage.is_won)
        self.assertTrue(lost_stage.is_lost_stage)
        source_names = self.env["utm.source"].search([]).mapped("name")
        self.assertIn("Web Site", source_names)
        self.assertIn("Etkinlik / Fuar", source_names)
        test_lead = self.lead.create({"name": "Product Tab Lead", "type": "lead"})
        test_lead.write({
            "product_line_ids": [(
                0, 0,
                {
                    "product_id": self.product.id,
                    "product_uom_qty": 2.0,
                }
            )]
        })
        self.assertEqual(len(test_lead.product_line_ids), 1)
        self.assertEqual(test_lead.product_line_ids.product_id, self.product)

    def test_02_end_to_end_flow(self):
        new_stage = self.env["crm.stage"].search([("name", "=", "Yeni Lead")], limit=1)
        contacted_stage = self.env["crm.stage"].search([("name", "=", "İletişime Geçildi")], limit=1)
        preparing_stage = self.env["crm.stage"].search([("name", "=", "Teklif Hazırlanıyor")], limit=1)
        sent_stage = self.env["crm.stage"].search([("name", "=", "Teklif Gönderildi")], limit=1)
        negotiation_stage = self.env["crm.stage"].search([("name", "=", "Pazarlık")], limit=1)
        won_stage = self.env["crm.stage"].search([("name", "=", "Kazanıldı")], limit=1)
        lead = self.lead.create({
            "name": "Pipeline Test Lead",
            "type": "lead",
            "contact_name": "Test Contact",
            "partner_name": "Test Customer",
            "email_from": "test@example.com",
            "stage_id": new_stage.id,
        })
        self.assertEqual(lead.type, "lead")
        self.assertTrue(self.env["mail.activity"].search_count([
            ("res_model", "=", "crm.lead"),
            ("res_id", "=", lead.id),
            ("summary", "=", "Yeni leadi değerlendir"),
        ]))

        wizard = self.env["crm.lead2opportunity.partner"].with_context(
            active_id=lead.id,
            active_ids=lead.ids,
            active_model="crm.lead",
        ).create({
            "lead_id": lead.id,
            "name": "convert",
            "action": "create",
        })
        wizard.action_apply()
        self.assertEqual(lead.type, "opportunity")
        lead.partner_id = self.partner.id

        lead.write({"stage_id": contacted_stage.id})
        self.assertEqual(lead.crm_flow_activity_key, "contacted")
        lead.write({"stage_id": preparing_stage.id})
        self.assertEqual(lead.crm_flow_activity_key, "prepare_quote")
        lead.write({"stage_id": sent_stage.id})
        self.assertEqual(lead.crm_flow_activity_key, "quote_followup")
        lead.write({"stage_id": negotiation_stage.id})
        self.assertEqual(lead.crm_flow_activity_key, "negotiation")

        action = lead.action_new_quotation()
        self.assertEqual(action["res_model"], "sale.order")
        quotation = self.env["sale.order"].with_context(action["context"]).create({
            "partner_id": self.partner.id,
            "opportunity_id": lead.id,
            "order_line": [(
                0, 0,
                {
                    "product_id": self.product.id,
                    "name": self.product.name,
                    "product_uom_qty": 1,
                    "price_unit": 100.0,
                }
            )],
        })
        self.assertEqual(quotation.opportunity_id, lead)
        lead.write({"stage_id": won_stage.id})
        self.assertTrue(lead.stage_id.is_won)
        self.assertEqual(quotation.state, "sale")
        self.assertEqual(quotation.opportunity_id, lead)

    def test_03_won_creates_quotation_when_missing(self):
        won_stage = self.env["crm.stage"].search([("name", "=", "Kazanıldı")], limit=1)
        opportunity = self.lead.create({
            "name": "Won Auto Quotation",
            "type": "opportunity",
            "partner_id": self.partner.id,
            "product_line_ids": [(
                0, 0,
                {
                    "product_id": self.product.id,
                    "name": self.product.name,
                    "product_uom_qty": 3.0,
                    "price_unit": 95.0,
                }
            )],
        })
        opportunity.write({"stage_id": won_stage.id})
        self.assertEqual(len(opportunity.order_ids), 1)
        self.assertEqual(opportunity.order_ids.state, "draft")
        self.assertEqual(opportunity.order_ids.opportunity_id, opportunity)
        self.assertEqual(opportunity.order_ids.order_line.product_id, self.product)

    def test_04_message_new_sets_initial_stage_and_blocks_recent_duplicates(self):
        team = self.env["crm.team"].search([], limit=1)
        initial_stage = self.lead._crm_clean_setup_get_initial_stage(team_id=team.id)
        msg_dict = {
            "subject": "Mail Gateway Test",
            "from": "customer@example.com",
            "body": "<p>Hello support</p>",
            "message_id": "<mail-gateway-test-1@example.com>",
        }

        lead = self.lead.message_new(msg_dict, custom_values={
            "team_id": team.id,
            "type": "opportunity",
        })
        self.assertEqual(lead.stage_id, initial_stage)

        duplicate = self.lead.message_new({
            **msg_dict,
            "message_id": "<mail-gateway-test-2@example.com>",
        }, custom_values={
            "team_id": team.id,
            "type": "opportunity",
        })
        self.assertEqual(duplicate.id, lead.id)
