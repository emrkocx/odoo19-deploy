MODULE_NAME = "crm_clean_setup_v19"

STAGE_SPECS = [
    {"xmlid": "stage_yeni_lead", "name": "Yeni Lead", "sequence": 10, "fold": False, "is_won": False, "is_lost_stage": False},
    {"xmlid": "stage_iletisime_gecildi", "name": "İletişime Geçildi", "sequence": 20, "fold": False, "is_won": False, "is_lost_stage": False},
    {"xmlid": "stage_teklif_hazirlaniyor", "name": "Teklif Hazırlanıyor", "sequence": 30, "fold": False, "is_won": False, "is_lost_stage": False},
    {"xmlid": "stage_teklif_gonderildi", "name": "Teklif Gönderildi", "sequence": 40, "fold": False, "is_won": False, "is_lost_stage": False},
    {"xmlid": "stage_musteri_bekleniyor", "name": "Müşteri Bekleniyor", "sequence": 50, "fold": False, "is_won": False, "is_lost_stage": False},
    {"xmlid": "stage_pazarlik", "name": "Pazarlık", "sequence": 60, "fold": False, "is_won": False, "is_lost_stage": False},
    {"xmlid": "stage_kazanildi", "name": "Kazanıldı", "sequence": 70, "fold": True, "is_won": True, "is_lost_stage": False},
    {"xmlid": "stage_kaybedildi", "name": "Kaybedildi", "sequence": 80, "fold": True, "is_won": False, "is_lost_stage": True},
]

SOURCE_SPECS = [
    ("utm_source_website", "Web Site"),
    ("utm_source_referans", "Referans"),
    ("utm_source_linkedin", "LinkedIn"),
    ("utm_source_instagram", "Instagram"),
    ("utm_source_telefon", "Telefon"),
    ("utm_source_etkinlik", "Etkinlik / Fuar"),
]

TAG_SPECS = [
    ("crm_tag_sicak", "Sıcak Lead", 1),
    ("crm_tag_soguk", "Soğuk Lead", 3),
    ("crm_tag_vip", "VIP", 2),
    ("crm_tag_kurumsal", "Kurumsal", 4),
    ("crm_tag_acil", "Acil", 6),
]

ACTIVITY_RULE_SPECS = [
    ("auto_stage_iletisime_gecildi", "İletişime Geçildi aktivitesi", "stage_iletisime_gecildi"),
    ("auto_stage_teklif_hazirlaniyor", "Teklif Hazırlanıyor aktivitesi", "stage_teklif_hazirlaniyor"),
    ("auto_stage_teklif_gonderildi", "Teklif Gönderildi aktivitesi", "stage_teklif_gonderildi"),
    ("auto_stage_musteri_bekleniyor", "Müşteri Bekleniyor aktivitesi", "stage_musteri_bekleniyor"),
    ("auto_stage_pazarlik", "Pazarlık aktivitesi", "stage_pazarlik"),
    ("auto_stage_yeni_lead", "Yeni Lead aktivitesi", "stage_yeni_lead"),
]


def post_init_hook(env):
    _enable_leads(env)
    _configure_teams(env)
    _configure_sources(env)
    _configure_tags(env)
    _configure_stages(env)
    _configure_automations(env)


def _enable_leads(env):
    lead_group = env.ref("crm.group_use_lead", raise_if_not_found=False)
    if not lead_group:
        return
    sales_groups = [
        env.ref("sales_team.group_sale_salesman", raise_if_not_found=False),
        env.ref("sales_team.group_sale_salesman_all_leads", raise_if_not_found=False),
        env.ref("sales_team.group_sale_manager", raise_if_not_found=False),
    ]
    for group in filter(None, sales_groups):
        if lead_group not in group.implied_ids:
            group.write({"implied_ids": [(4, lead_group.id)]})


def _configure_teams(env):
    teams = env["crm.team"].search([])
    if teams:
        teams.write({"use_leads": True})


def _configure_stages(env):
    stage_model = env["crm.stage"].sudo()
    imd_model = env["ir.model.data"].sudo()
    global_stages = stage_model.search([("team_ids", "=", False)], order="sequence, id")
    used_stages = stage_model.browse()

    for index, spec in enumerate(STAGE_SPECS):
        stage = env.ref(f"{MODULE_NAME}.{spec['xmlid']}", raise_if_not_found=False)
        if not stage:
            named_stage = stage_model.search([("name", "=", spec["name"]), ("team_ids", "=", False)], limit=1)
            if named_stage:
                stage = named_stage
            elif index < len(global_stages):
                stage = global_stages[index]
            else:
                stage = stage_model.create({"name": spec["name"]})
        stage.write({
            "name": spec["name"],
            "sequence": spec["sequence"],
            "fold": spec["fold"],
            "is_won": spec["is_won"],
            "is_lost_stage": spec["is_lost_stage"],
            "team_ids": [(5, 0, 0)],
        })
        used_stages |= stage
        if not imd_model.search([("module", "=", MODULE_NAME), ("name", "=", spec["xmlid"]), ("model", "=", "crm.stage")], limit=1):
            imd_model.create({
                "module": MODULE_NAME,
                "name": spec["xmlid"],
                "model": "crm.stage",
                "res_id": stage.id,
                "noupdate": True,
            })

    extra_stages = global_stages - used_stages
    if extra_stages:
        extra_stages.write({"fold": True, "sequence": 1000})


def _configure_sources(env):
    source_model = env["utm.source"].sudo()
    imd_model = env["ir.model.data"].sudo()
    for xmlid, name in SOURCE_SPECS:
        imd_record = imd_model.search([("module", "=", MODULE_NAME), ("name", "=", xmlid), ("model", "=", "utm.source")], limit=1)
        source = env.ref(f"{MODULE_NAME}.{xmlid}", raise_if_not_found=False)
        named_source = source_model.search([("name", "=", name)], limit=1)
        if source and named_source and source != named_source:
            if imd_record:
                imd_record.res_id = named_source.id
            source = named_source
        if not source:
            source = named_source
        if not source:
            source = source_model.create({"name": name})
        else:
            if source.name != name:
                source.write({"name": name})
        if not imd_record:
            imd_model.create({
                "module": MODULE_NAME,
                "name": xmlid,
                "model": "utm.source",
                "res_id": source.id,
                "noupdate": True,
            })
        elif imd_record.res_id != source.id:
            imd_record.res_id = source.id


def _configure_tags(env):
    tag_model = env["crm.tag"].sudo()
    imd_model = env["ir.model.data"].sudo()
    for xmlid, name, color in TAG_SPECS:
        imd_record = imd_model.search([("module", "=", MODULE_NAME), ("name", "=", xmlid), ("model", "=", "crm.tag")], limit=1)
        tag = env.ref(f"{MODULE_NAME}.{xmlid}", raise_if_not_found=False)
        named_tag = tag_model.search([("name", "=", name)], limit=1)
        if tag and named_tag and tag != named_tag:
            if imd_record:
                imd_record.res_id = named_tag.id
            tag = named_tag
        if not tag:
            tag = named_tag
        if not tag:
            tag = tag_model.create({"name": name, "color": color})
        else:
            tag.write({"name": name, "color": color})
        if not imd_record:
            imd_model.create({
                "module": MODULE_NAME,
                "name": xmlid,
                "model": "crm.tag",
                "res_id": tag.id,
                "noupdate": True,
            })
        elif imd_record.res_id != tag.id:
            imd_record.res_id = tag.id


def _configure_automations(env):
    model = env.ref("crm.model_crm_lead")
    stage_field = env["ir.model.fields"].search([("model", "=", "crm.lead"), ("name", "=", "stage_id")], limit=1)
    for xmlid, name, stage_xmlid in ACTIVITY_RULE_SPECS:
        stage = env.ref(f"{MODULE_NAME}.{stage_xmlid}", raise_if_not_found=False)
        if not stage:
            continue
        automation = env.ref(f"{MODULE_NAME}.{xmlid}", raise_if_not_found=False)
        vals = {
            "name": name,
            "model_id": model.id,
            "trigger": "on_stage_set",
            "trigger_field_ids": [(6, 0, [stage_field.id])] if stage_field else False,
            "trg_field_ref": stage.id,
            "active": True,
        }
        if automation:
            automation.write(vals)
        else:
            automation = env["base.automation"].create(vals)
            env["ir.model.data"].sudo().create({
                "module": MODULE_NAME,
                "name": xmlid,
                "model": "base.automation",
                "res_id": automation.id,
                "noupdate": True,
            })
        action = env["ir.actions.server"].search([("base_automation_id", "=", automation.id)], limit=1)
        action_vals = {
            "name": f"{name} aksiyonu",
            "model_id": model.id,
            "state": "code",
            "usage": "base_automation",
            "base_automation_id": automation.id,
            "code": "record._crm_clean_setup_sync_after_stage_change()",
        }
        if action:
            action.write(action_vals)
        else:
            env["ir.actions.server"].create(action_vals)
