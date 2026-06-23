from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    nc_base_url = fields.Char(string="Nextcloud Base URL")
    nc_webdav_url = fields.Char(string="Nextcloud WebDAV URL")
    nc_share_root_path = fields.Char(string="Nextcloud Share Root Path")
    nc_username = fields.Char(string="Nextcloud Username")
    nc_password = fields.Char(string="Nextcloud Password")

    def set_values(self):
        super().set_values()
        icp = self.env["ir.config_parameter"].sudo()
        icp.set_param("crm_nextcloud_auto_sync.nc_base_url", self.nc_base_url or "")
        icp.set_param("crm_nextcloud_auto_sync.nc_webdav_url", self.nc_webdav_url or "")
        icp.set_param("crm_nextcloud_auto_sync.nc_share_root_path", self.nc_share_root_path or "")
        icp.set_param("crm_nextcloud_auto_sync.nc_username", self.nc_username or "")
        icp.set_param("crm_nextcloud_auto_sync.nc_password", self.nc_password or "")

    def get_values(self):
        res = super().get_values()
        icp = self.env["ir.config_parameter"].sudo()

        res.update(
            nc_base_url=icp.get_param(
                "crm_nextcloud_auto_sync.nc_base_url",
                default="https://cloud.isar.co",
            ),
            nc_webdav_url=icp.get_param(
                "crm_nextcloud_auto_sync.nc_webdav_url",
                default="https://cloud.isar.co/remote.php/dav/files/B0DD1A72-8CBD-4C8E-A584-3D3BD5D019B5/IGPA/Odoo/Attachments",
            ),
            nc_share_root_path=icp.get_param(
                "crm_nextcloud_auto_sync.nc_share_root_path",
                default="/IGPA/Odoo/Attachments",
            ),
            nc_username=icp.get_param(
                "crm_nextcloud_auto_sync.nc_username",
                default="emreadmin",
            ),
            nc_password=icp.get_param(
                "crm_nextcloud_auto_sync.nc_password",
                default="Tyzmos-9tasvy-curgyx!",
            ),
        )
        return res