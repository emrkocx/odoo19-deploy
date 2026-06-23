# -*- coding: utf-8 -*-
from odoo import fields, models


class CrmStage(models.Model):
    _inherit = "crm.stage"

    allowed_user_ids = fields.Many2many(
        comodel_name="res.users",
        relation="crm_stage_allowed_user_rel",
        column1="stage_id",
        column2="user_id",
        string="Yetkili Kullanıcılar",
    )
    allowed_group_ids = fields.Many2many(
        comodel_name="res.groups",
        relation="crm_stage_allowed_group_rel",
        column1="stage_id",
        column2="group_id",
        string="Yetkili Gruplar",
    )
