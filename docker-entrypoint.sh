#!/bin/sh
set -eu

: "${DB_HOST:?DB_HOST environment variable is required}"
: "${DB_PASSWORD:?DB_PASSWORD environment variable is required}"
: "${ADMIN_PASSWORD:?ADMIN_PASSWORD environment variable is required}"

DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-test}"
DB_USER="${DB_USER:-odoo}"
LIST_DB="${LIST_DB:-True}"

cat > /etc/odoo/odoo.conf <<EOF
[options]

admin_passwd = ${ADMIN_PASSWORD}

db_host = ${DB_HOST}
db_port = ${DB_PORT}
db_user = ${DB_USER}
db_password = ${DB_PASSWORD}
db_name = ${DB_NAME}

addons_path = /opt/odoo/odoo-19.0/addons,/opt/odoo/odoo-19.0/custom_addons/odoo-custom-modules

data_dir = /opt/odoo/.local/share/Odoo

http_port = 8069
http_interface = 0.0.0.0

proxy_mode = True
list_db = ${LIST_DB}

log_level = info
EOF

exec "$@"