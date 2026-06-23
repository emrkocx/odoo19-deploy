#!/bin/sh
set -eu

: "${DB_HOST:?DB_HOST environment variable is required}"
: "${DB_PASSWORD:?DB_PASSWORD environment variable is required}"
: "${ADMIN_PASSWORD:?ADMIN_PASSWORD environment variable is required}"

DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-test}"
DB_USER="${DB_USER:-odoo}"

cat > /etc/odoo/odoo.conf <<EOF
[options]
admin_passwd = ${ADMIN_PASSWORD}
db_host = ${DB_HOST}
db_port = ${DB_PORT}
db_user = ${DB_USER}
db_password = ${DB_PASSWORD}
db_name = ${DB_NAME}
dbfilter = ^${DB_NAME}$
list_db = False
addons_path = /opt/odoo/addons,/mnt/extra-addons
data_dir = /var/lib/odoo
http_interface = 0.0.0.0
http_port = 8069
proxy_mode = True
log_level = info
EOF

exec "$@"
