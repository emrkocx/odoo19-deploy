from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    default_contact_id = fields.Many2one(
        "res.partner",
        string="Varsayılan İrtibat",
        domain="[('parent_id', '=', id), ('type', '=', 'contact'), ('is_company', '=', False)]",
        help="Bu şirket için kullanılacak varsayılan kişi.",
    )

    def action_toggle_default_contact(self):
        for partner in self:
            parent = partner.parent_id
            if not parent or partner.type != "contact" or partner.is_company:
                continue
            if parent.default_contact_id == partner:
                parent.default_contact_id = False
            else:
                parent.default_contact_id = partner
        return True
