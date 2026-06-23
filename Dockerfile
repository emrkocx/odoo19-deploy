FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        curl \
        fonts-dejavu-core \
        gcc \
        git \
        libevent-dev \
        libffi-dev \
        libjpeg-dev \
        libldap2-dev \
        libpq-dev \
        libsasl2-dev \
        libssl-dev \
        libxml2-dev \
        libxslt1-dev \
        node-less \
        npm \
        postgresql-client \
        wkhtmltopdf \
        zlib1g-dev \
    && npm install -g rtlcss \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --home-dir /var/lib/odoo --shell /bin/bash odoo \
    && mkdir -p /opt/odoo /mnt/extra-addons /etc/odoo \
    && chown -R odoo:odoo /opt/odoo /mnt/extra-addons /etc/odoo /var/lib/odoo

WORKDIR /opt/odoo

COPY --chown=odoo:odoo odoo19/odoo-19.0/ /opt/odoo/
RUN pip install --upgrade pip setuptools wheel \
    && pip install -r requirements.txt

COPY --chown=odoo:odoo odoo-custom-modules/ /mnt/extra-addons/
COPY --chown=odoo:odoo docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/docker-entrypoint.sh \
    && chmod +x /usr/local/bin/docker-entrypoint.sh

USER odoo

EXPOSE 8069

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["python", "/opt/odoo/odoo-bin", "-c", "/etc/odoo/odoo.conf"]
