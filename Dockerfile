FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        curl \
        gcc \
        git \
        gettext-base \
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
        fonts-dejavu-core \
    && npm install -g rtlcss \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --home-dir /opt/odoo --shell /bin/bash odoo \
    && mkdir -p /opt/odoo/odoo-19.0 \
    && mkdir -p /opt/odoo/.local/share/Odoo \
    && mkdir -p /etc/odoo \
    && mkdir -p /var/log/odoo19

WORKDIR /opt/odoo

COPY --chown=odoo:odoo odoo/odoo-19.0/ /opt/odoo/odoo-19.0/
COPY --chown=odoo:odoo odoo-custom-modules/ /opt/odoo/odoo-19.0/custom_addons/odoo-custom-modules/
COPY --chown=odoo:odoo requirements.txt /tmp/custom-requirements.txt
COPY --chown=odoo:odoo docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

RUN pip install --upgrade pip setuptools wheel \
    && pip install -r /opt/odoo/odoo-19.0/requirements.txt \
    && if [ -s /tmp/custom-requirements.txt ]; then pip install -r /tmp/custom-requirements.txt; fi

RUN sed -i 's/\r$//' /usr/local/bin/docker-entrypoint.sh \
    && chmod +x /usr/local/bin/docker-entrypoint.sh \
    && chown -R odoo:odoo /opt/odoo /etc/odoo /var/log/odoo19

USER odoo

EXPOSE 8069

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["python", "/opt/odoo/odoo-19.0/odoo-bin", "-c", "/etc/odoo/odoo.conf"]