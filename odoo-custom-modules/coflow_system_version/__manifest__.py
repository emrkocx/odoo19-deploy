# -*- coding: utf-8 -*-
{
    "name": "Coflow System Version",
    "summary": "Global system version setting",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "author": "Coflow Teknoloji",
    "license": "LGPL-3",
    "depends": [
        "base_setup",
    ],
    "data": [
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "coflow_system_version/static/src/js/system_version_systray.js",
            "coflow_system_version/static/src/xml/system_version_systray.xml",
            "coflow_system_version/static/src/scss/system_version_systray.scss",
        ],
    },
    "installable": True,
    "application": False,
}
