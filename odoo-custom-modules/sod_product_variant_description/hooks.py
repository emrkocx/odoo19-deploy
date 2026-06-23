# Copyright 2018-2025 Sodexis
# License OPL-1 (See LICENSE file for full copyright and licensing details).

import logging

_logger = logging.getLogger(__name__)


def post_init_hook(env):
    _logger.info("Update product_product columns from product_template")
    env.cr.execute(
        """
    UPDATE product_product
        SET description_purchase = tmpl.description_purchase,
            description_sale = tmpl.description_sale,
            description_picking = tmpl.description_picking,
            description_pickingin = tmpl.description_pickingin,
            description_pickingout = tmpl.description_pickingout
    FROM product_template as tmpl
    WHERE product_product.product_tmpl_id = tmpl.id
    """
    )
