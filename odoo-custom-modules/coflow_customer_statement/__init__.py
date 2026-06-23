# -*- coding: utf-8 -*-
from . import models
from . import report


def _create_mail_template(env):
    """Create mail template for customer statement after module installation."""
    template_vals = {
        'name': 'Müşteri Ekstresi',
        'model_id': env.ref('base.model_res_partner').id,
        'subject': 'Müşteri Ekstreniz - {{ object.name }}',
        'email_from': '{{ (object.company_id.email or user.email) }}',
        'email_to': '{{ object.email }}',
        'lang': '{{ object.lang }}',
        'body_html': '''
<div style="margin: 0px; padding: 0px; font-family: Arial, sans-serif;">
    <p style="margin: 0px; padding: 0px; font-size: 14px;">
        Sayın <strong>{{ object.name }}</strong>,
    </p>
    <br/>
    <p style="margin: 0px; padding: 0px; font-size: 14px;">
        Ekte müşteri ekstrenizi bulabilirsiniz.
    </p>
    <br/>
    <p style="margin: 0px; padding: 0px; font-size: 14px;">
        Ekstre detayları:
    </p>
    <ul style="margin: 10px 0px; padding: 0px 20px; font-size: 14px;">
        <li>Müşteri: <strong>{{ object.name }}</strong></li>
        <li>Şirket: <strong>{{ object.company_id.name or 'N/A' }}</strong></li>
    </ul>
    <br/>
    <p style="margin: 0px; padding: 0px; font-size: 14px;">
        Herhangi bir sorunuz veya düzeltme talebiniz olursa lütfen bizimle iletişime geçmekten çekinmeyin.
    </p>
    <br/>
    <p style="margin: 0px; padding: 0px; font-size: 14px;">
        Saygılarımızla,
    </p>
    <br/>
    <p style="margin: 0px; padding: 0px; font-size: 14px;">
        <strong>{{ user.company_id.name }}</strong>
    </p>
    <p style="margin: 0px; padding: 0px; font-size: 12px; color: #888;">
        {% if user.company_id.phone %}Tel: {{ user.company_id.phone }}{% endif %}
        {% if user.company_id.email %} | E-posta: {{ user.company_id.email }}{% endif %}
    </p>
</div>
''',
        'auto_delete': False,
    }

    # Check if template already exists
    existing = env['mail.template'].search([
        ('name', '=', 'Müşteri Ekstresi'),
        ('model_id', '=', env.ref('base.model_res_partner').id)
    ], limit=1)

    if not existing:
        env['mail.template'].create(template_vals)
