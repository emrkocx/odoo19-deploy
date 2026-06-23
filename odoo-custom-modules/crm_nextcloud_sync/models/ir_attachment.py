import base64
import logging
import mimetypes
import posixpath
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote

import requests
from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class IrAttachment(models.Model):
    _inherit = "ir.attachment"

    nextcloud_uploaded = fields.Boolean(string="Nextcloud Uploaded", readonly=True, copy=False)
    nextcloud_public_url = fields.Char(string="Nextcloud Public URL", readonly=True, copy=False)
    nextcloud_file_path = fields.Char(string="Nextcloud File Path", readonly=True, copy=False)
    nextcloud_error = fields.Text(string="Nextcloud Error", readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)

        if self.env.context.get("skip_nextcloud_sync"):
            return records

        for record in records:
            record._try_auto_nextcloud_sync()

        return records

    def write(self, vals):
        res = super().write(vals)

        if self.env.context.get("skip_nextcloud_sync"):
            return res

        for record in self:
            record._try_auto_nextcloud_sync()

        return res

    def _try_auto_nextcloud_sync(self):
        self.ensure_one()

        try:
            if not self._is_eligible_for_sync():
                return

            self._sync_to_nextcloud()
        except Exception as exc:
            _logger.exception("Nextcloud sync failed for attachment ID %s", self.id)
            try:
                self.with_context(skip_nextcloud_sync=True).sudo().write({
                    "nextcloud_error": str(exc),
                })
            except Exception:
                _logger.exception("Failed to store nextcloud_error for attachment ID %s", self.id)

    def _is_eligible_for_sync(self):
        self.ensure_one()

        allowed_models = ("crm.lead", "sale.order", "purchase.order")
        excluded_models = (
            "res.users",
            "res.company",
            "res.partner",
            "mail.message",
            "mail.compose.message",
            "mail.template",
            "ir.ui.view",
        )

        if self.nextcloud_uploaded:
            return False

        if self.type != "binary":
            return False

        if not self.datas:
            return False

        if not self.res_model or not self.res_id:
            return False

        # İmza, logo, avatar, inline image gibi alanlara bağlı attachment'ları alma
        if self.res_field:
            return False

        # Mail / kullanıcı / şablon / company tarafını asla taşıma
        if self.res_model in excluded_models:
            return False

        # Sadece business kayıtları sync olsun
        if self.res_model not in allowed_models:
            return False

        return True

    def _sync_to_nextcloud(self):
        self.ensure_one()

        lead, subfolder = self._resolve_target_lead_and_subfolder()
        if not lead:
            return

        config = self._get_nextcloud_config()
        company = self._resolve_target_company()
        company_folder = self._build_company_folder_name(company)
        crm_folder = self._build_crm_folder_name(lead)
        filename = self._sanitize_filename(self.name or f"attachment_{self.id}")

        base_folder = posixpath.join(company_folder, crm_folder)
        relative_folder = base_folder if not subfolder else posixpath.join(base_folder, subfolder)
        relative_file_path = posixpath.join(relative_folder, filename)

        file_bytes = base64.b64decode(self.datas)

        self._ensure_remote_folders(relative_folder, config)
        relative_file_path = self._get_available_remote_path(relative_file_path, config)
        self._upload_file(relative_file_path, file_bytes, config)
        public_url = self._create_public_link(relative_file_path, config)

        self.with_context(skip_nextcloud_sync=True).sudo().write({
            "nextcloud_uploaded": True,
            "nextcloud_public_url": public_url,
            "nextcloud_file_path": relative_file_path,
            "nextcloud_error": False,
        })

        self._post_message_links(public_url)
        # self._append_link_to_activity_notes(lead, public_url)

        # Binary temizliği burada otomatik yapılmıyor.
        # Temizlik cron üzerinden kontrollü şekilde yapılacak.

    def _resolve_target_lead_and_subfolder(self):
        self.ensure_one()

        if self.res_model == "crm.lead":
            lead = self.env["crm.lead"].browse(self.res_id).exists()
            return lead, ""

        if self.res_model == "sale.order":
            sale = self.env["sale.order"].browse(self.res_id).exists()
            lead = sale.opportunity_id if sale else False
            return lead, "Satış"

        if self.res_model == "purchase.order":
            purchase = self.env["purchase.order"].browse(self.res_id).exists()
            lead = purchase.crm_lead_id if purchase else False
            return lead, "Satınalma"

        return False, ""

    def _resolve_target_company(self):
        self.ensure_one()

        if self.res_model == "crm.lead":
            lead = self.env["crm.lead"].browse(self.res_id).exists()
            return lead.company_id if lead else False

        if self.res_model == "sale.order":
            sale = self.env["sale.order"].browse(self.res_id).exists()
            return sale.company_id if sale else False

        if self.res_model == "purchase.order":
            purchase = self.env["purchase.order"].browse(self.res_id).exists()
            return purchase.company_id if purchase else False

        return False

    def _get_nextcloud_config(self):
        icp = self.env["ir.config_parameter"].sudo()

        base_url = (icp.get_param("crm_nextcloud_auto_sync.nc_base_url") or "").strip()
        webdav_url = (icp.get_param("crm_nextcloud_auto_sync.nc_webdav_url") or "").strip()
        share_root_path = (icp.get_param("crm_nextcloud_auto_sync.nc_share_root_path") or "").strip()
        username = (icp.get_param("crm_nextcloud_auto_sync.nc_username") or "").strip()
        password = (icp.get_param("crm_nextcloud_auto_sync.nc_password") or "").strip()

        if not all([base_url, webdav_url, share_root_path, username, password]):
            raise UserError(_("Nextcloud ayarları eksik. Ayarlar ekranını kontrol edin."))

        return {
            "base_url": base_url.rstrip("/"),
            "webdav_url": webdav_url.rstrip("/"),
            "share_root_path": share_root_path.rstrip("/"),
            "username": username,
            "password": password,
        }

    def _build_company_folder_name(self, company):
        self.ensure_one()

        if not company:
            return "NoCompany"

        company_name = (company.name or "").strip()
        if not company_name:
            return f"Company-{company.id}"

        return self._sanitize_filename(company_name)

    def _build_crm_folder_name(self, lead):
        self.ensure_one()

        sequence = (getattr(lead, "crm_order_sequence", False) or "").strip()
        opportunity_name = (getattr(lead, "name", False) or "").strip()

        if opportunity_name:
            opportunity_name = opportunity_name[:120].strip()

        parts = []
        if sequence:
            parts.append(sequence)

        if opportunity_name:
            parts.append(opportunity_name)

        if parts:
            return self._sanitize_filename(" - ".join(parts))

        return f"CRM-{lead.id:06d}"

    def _sanitize_filename(self, filename):
        filename = (filename or "").strip()
        filename = re.sub(r'[\\/:*?"<>|]+', "_", filename)
        return filename or f"attachment_{self.id}"

    def _encode_path(self, path_value):
        return "/".join(quote(part) for part in path_value.split("/") if part)

    def _build_webdav_target(self, relative_path, config):
        return f"{config['webdav_url']}/{self._encode_path(relative_path)}"

    def _ensure_remote_folders(self, folder_path, config):
        auth = (config["username"], config["password"])
        current_path = ""

        for part in folder_path.split("/"):
            current_path = f"{current_path}/{part}" if current_path else part
            url = self._build_webdav_target(current_path, config)
            response = requests.request("MKCOL", url, auth=auth, timeout=60)

            if response.status_code not in (201, 405):
                raise UserError(_(
                    "Nextcloud klasör oluşturma hatası.\nKlasör: %s\nDurum: %s\nCevap: %s"
                ) % (current_path, response.status_code, response.text))

    def _remote_exists(self, relative_path, config):
        auth = (config["username"], config["password"])
        url = self._build_webdav_target(relative_path, config)
        response = requests.request("HEAD", url, auth=auth, timeout=30)
        return response.status_code == 200

    def _get_available_remote_path(self, relative_file_path, config):
        if not self._remote_exists(relative_file_path, config):
            return relative_file_path

        if "." in relative_file_path:
            base, ext = relative_file_path.rsplit(".", 1)
            ext = "." + ext
        else:
            base, ext = relative_file_path, ""

        index = 1
        while True:
            candidate = f"{base}({index}){ext}"
            if not self._remote_exists(candidate, config):
                return candidate
            index += 1

    def _upload_file(self, relative_file_path, file_bytes, config):
        auth = (config["username"], config["password"])
        url = self._build_webdav_target(relative_file_path, config)

        headers = {}
        mime = mimetypes.guess_type(self.name or "")[0]
        if mime:
            headers["Content-Type"] = mime

        response = requests.put(
            url,
            data=file_bytes,
            auth=auth,
            headers=headers,
            timeout=300,
        )

        if response.status_code not in (201, 204):
            raise UserError(_(
                "Nextcloud dosya yükleme hatası.\nDurum: %s\nCevap: %s"
            ) % (response.status_code, response.text))

    def _create_public_link(self, relative_file_path, config):
        auth = (config["username"], config["password"])
        share_api = f"{config['base_url']}/ocs/v1.php/apps/files_sharing/api/v1/shares"

        headers = {"OCS-APIRequest": "true"}
        data = {
            "path": f"{config['share_root_path']}/{relative_file_path}",
            "shareType": 3,
        }

        response = requests.post(
            share_api,
            auth=auth,
            headers=headers,
            data=data,
            timeout=60,
        )

        if response.status_code not in (200, 201):
            raise UserError(_(
                "Nextcloud public link oluşturma hatası.\nDurum: %s\nCevap: %s"
            ) % (response.status_code, response.text))

        root = ET.fromstring(response.text)
        url_node = root.find(".//data/url")

        if url_node is None or not url_node.text:
            raise UserError(_("Nextcloud public link cevabı parse edilemedi."))

        return url_node.text

    def _post_message_links(self, public_url):
        self.ensure_one()

        filename = escape(self.name or "-")
        safe_url = escape(public_url)

        body = Markup(
            'Nextcloud dosyası oluşturuldu: '
            '<a href="%s" target="_blank">%s</a>'
        ) % (safe_url, filename)

        record = self.env[self.res_model].browse(self.res_id).exists()
        if record and hasattr(record, "message_post"):
            record.message_post(
                body=body,
                message_type="comment",
                subtype_xmlid="mail.mt_note",
            )

        lead, _subfolder = self._resolve_target_lead_and_subfolder()
        if lead and record != lead:
            lead.message_post(
                body=body,
                message_type="comment",
                subtype_xmlid="mail.mt_note",
            )

    def _append_link_to_activity_notes(self, lead, public_url):
        activities = self.env["mail.activity"].sudo().search([
            ("res_model", "=", "crm.lead"),
            ("res_id", "=", lead.id),
        ])

        for activity in activities:
            current_note = activity.note or ""
            extra = '<br/><br/><b>Nextcloud Public Link:</b> <a href="%s" target="_blank">%s</a>' % (
                public_url,
                public_url,
            )
            activity.note = current_note + extra

    def _cleanup_odoo_binary(self):
        self.ensure_one()

        vals = {
            "datas": False,
            "db_datas": False,
            "store_fname": False,
            "file_size": 0,
            "checksum": False,
            "index_content": False,
            "description": (
                (((self.description or "").strip() + "\n") if self.description else "") +
                (f"Nextcloud Link: {self.nextcloud_public_url}" if self.nextcloud_public_url else "")
            ).strip(),
        }

        self.with_context(skip_nextcloud_sync=True).sudo().write(vals)

    def cron_cleanup_large_attachments(self):
        limit_size = 10 * 1024 * 1024  # 10 MB

        domain = [
            ("nextcloud_uploaded", "=", True),
            ("file_size", ">", limit_size),
            ("file_size", ">", 0),
            ("type", "=", "binary"),
            ("nextcloud_error", "in", [False, ""]),
        ]

        attachments = self.sudo().search(domain, order="id asc", limit=500)

        _logger.info("Cron cleanup: %s attachment bulundu", len(attachments))

        for att in attachments:
            try:
                att._cleanup_odoo_binary()
            except Exception:
                _logger.exception("Cleanup error for attachment ID %s", att.id)
