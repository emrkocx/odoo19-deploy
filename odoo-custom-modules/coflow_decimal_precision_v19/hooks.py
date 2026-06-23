from odoo import api


def post_init_hook(env):
    if not isinstance(env, api.Environment):
        raise TypeError("post_init_hook expects an Odoo Environment instance")

    env["res.currency"].sudo()._coflow_apply_decimal_precision()
