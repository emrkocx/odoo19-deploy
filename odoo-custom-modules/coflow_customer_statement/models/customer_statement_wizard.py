# -*- coding: utf-8 -*-
import base64
import io
from datetime import date, timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools import format_date, format_amount


class CustomerStatementWizard(models.TransientModel):
    _name = 'coflow.customer.statement.wizard'
    _description = 'Müşteri Ekstresi Wizard'

    company_id = fields.Many2one(
        'res.company',
        string='Şirket',
        required=True,
        default=lambda self: self.env.company,
    )
    partner_ids = fields.Many2many(
        'res.partner',
        string='Müşteriler',
        required=True,
        domain="[('customer_rank', '>', 0)]",
    )
    date_from = fields.Date(
        string='Başlangıç Tarihi',
        required=True,
        default=lambda self: date.today().replace(day=1),
    )
    date_to = fields.Date(
        string='Bitiş Tarihi',
        required=True,
        default=lambda self: date.today(),
    )
    move_state_filter = fields.Selection([
        ('posted', 'Sadece Onaylı (Posted)'),
        ('draft_posted', 'Taslak + Onaylı (Draft + Posted)'),
        ('all', 'Tümü (Draft + Posted + Cancel)'),
    ], string='Hareket Durumu', default='posted',
        help='Hangi durumdaki muhasebe hareketlerinin gösterileceğini seçin.')
    include_payments = fields.Boolean(
        string='Ödemeleri Dahil Et',
        default=True,
        help='İşaretlenirse ödeme kayıtları (tahsilat/tediye) da ekstrede gösterilir.',
    )
    payment_state_filter = fields.Selection([
        ('all', 'Tüm Ödemeler'),
        ('posted', 'Sadece Onaylı Ödemeler'),
        ('reconciled', 'Sadece Eşleştirilmiş Ödemeler'),
    ], string='Ödeme Durumu', default='all',
        help='Hangi durumdaki ödemelerin gösterileceğini seçin.')
    only_unreconciled = fields.Boolean(
        string='Sadece Açık Kalemler',
        default=False,
        help='İşaretlenirse sadece kapatılmamış (açık) satırlar gösterilir.',
    )
    show_foreign_currency = fields.Boolean(
        string='Döviz Bilgisi Göster',
        default=False,
        help='İşaretlenirse işlem para birimi bilgisi de gösterilir.',
    )
    include_initial_balance = fields.Boolean(
        string='Açılış Bakiyesi Dahil',
        default=True,
        help='İşaretlenirse başlangıç tarihinden önceki bakiye açılış olarak gösterilir.',
    )
    group_by_partner = fields.Boolean(
        string='Partner Bazında Grupla',
        default=True,
        help='Çoklu partner seçiminde her partner için ayrı bölüm oluşturur.',
    )
    show_invoice_lines = fields.Boolean(
        string='Fatura Satırlarını Göster',
        default=False,
        help='İşaretlenirse her fatura için ürün/hizmet satırları detaylı olarak gösterilir.',
    )
    # Preview sonuçları için
    line_ids = fields.One2many(
        'coflow.customer.statement.line',
        'wizard_id',
        string='Ekstre Satırları',
    )

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for wizard in self:
            if wizard.date_from > wizard.date_to:
                raise UserError(_('Başlangıç tarihi bitiş tarihinden büyük olamaz.'))

    def _get_receivable_account_types(self):
        """Alacak hesap tiplerini döndür"""
        return ['asset_receivable']

    def _get_move_line_domain(self, partner, date_from=None, date_to=None):
        """
        Move line domain oluştur
        """
        domain = [
            ('company_id', '=', self.company_id.id),
            ('partner_id', '=', partner.id),
            ('account_id.account_type', 'in', self._get_receivable_account_types()),
        ]

        # Hareket durumu filtresi
        if self.move_state_filter == 'posted':
            domain.append(('parent_state', '=', 'posted'))
        elif self.move_state_filter == 'draft_posted':
            domain.append(('parent_state', 'in', ('draft', 'posted')))

        if date_from:
            domain.append(('date', '>=', date_from))

        if date_to:
            domain.append(('date', '<=', date_to))

        if self.only_unreconciled:
            # Odoo 19'da amount_residual > 0 veya full_reconcile_id = False
            domain.append(('amount_residual', '!=', 0))

        return domain

    def _compute_opening_balance(self, partner):
        """
        Başlangıç tarihinden önceki bakiyeyi hesapla
        """
        if not self.include_initial_balance:
            return 0.0

        domain = self._get_move_line_domain(partner, date_to=self.date_from - timedelta(days=1))
        # Eğer sadece açık kalemler seçiliyse, açılış bakiyesinde tüm hareketleri al
        if self.only_unreconciled:
            domain = [d for d in domain if d[0] != 'amount_residual']

        move_lines = self.env['account.move.line'].search(domain)
        return sum(move_lines.mapped('balance'))

    def _get_statement_lines(self, partner):
        """
        Partner için ekstre satırlarını getir
        """
        domain = self._get_move_line_domain(partner, self.date_from, self.date_to)

        move_lines = self.env['account.move.line'].search(
            domain,
            order='date asc, move_name asc, id asc'
        )

        return move_lines

    def _get_invoice_lines(self, move):
        """
        Fatura satırlarını getir (ürün/hizmet satırları)
        """
        invoice_lines = []
        # Sadece ürün/hizmet satırları (product_id olan veya display_type olmayan satırlar)
        for line in move.invoice_line_ids:
            if line.display_type in ('line_section', 'line_note'):
                continue
            invoice_lines.append({
                'product_code': line.product_id.default_code or '',
                'product_name': line.product_id.name or line.name or '',
                'description': line.name or '',
                'quantity': line.quantity,
                'uom': line.product_uom_id.name or '',
                'unit_price': line.price_unit,
                'discount': line.discount,
                'tax_names': ', '.join(line.tax_ids.mapped('name')) if line.tax_ids else '',
                'subtotal': line.price_subtotal,
                'total': line.price_total,
            })
        return invoice_lines

    def _prepare_statement_data(self, partner):
        """
        Partner için ekstre verilerini hazırla
        """
        opening_balance = self._compute_opening_balance(partner)
        move_lines = self._get_statement_lines(partner)

        lines = []
        running_balance = opening_balance
        total_debit = 0.0
        total_credit = 0.0

        for ml in move_lines:
            running_balance += ml.balance
            total_debit += ml.debit
            total_credit += ml.credit

            line_data = {
                'date': ml.date,
                'move_name': ml.move_id.name or '',
                'ref': ml.ref or ml.move_id.ref or '',
                'name': ml.name or '',
                'date_maturity': ml.date_maturity,
                'debit': ml.debit,
                'credit': ml.credit,
                'balance': ml.balance,
                'running_balance': running_balance,
                'currency_id': ml.currency_id.id if ml.currency_id != ml.company_currency_id else False,
                'amount_currency': ml.amount_currency if ml.currency_id != ml.company_currency_id else 0.0,
                'move_line_id': ml.id,
                'move_id': ml.move_id.id,
                'move_type': ml.move_id.move_type,
                'invoice_lines': [],
            }

            # Fatura satırlarını ekle (eğer seçenek aktifse ve fatura ise)
            if self.show_invoice_lines and ml.move_id.move_type in ('out_invoice', 'out_refund', 'in_invoice', 'in_refund'):
                line_data['invoice_lines'] = self._get_invoice_lines(ml.move_id)

            lines.append(line_data)

        return {
            'partner': partner,
            'opening_balance': opening_balance,
            'lines': lines,
            'total_debit': total_debit,
            'total_credit': total_credit,
            'closing_balance': running_balance,
            'period_net': total_debit - total_credit,
        }

    def _prepare_all_partners_data(self):
        """
        Tüm partnerlar için veri hazırla
        """
        data = []
        for partner in self.partner_ids:
            partner_data = self._prepare_statement_data(partner)
            data.append(partner_data)
        return data

    def _compute_aging_summary(self, partner):
        """
        Vade analizi özeti hesapla (0-30, 31-60, 61-90, 90+ gün)
        """
        today = date.today()

        domain = [
            ('company_id', '=', self.company_id.id),
            ('partner_id', '=', partner.id),
            ('account_id.account_type', 'in', self._get_receivable_account_types()),
            ('amount_residual', '!=', 0),
            ('parent_state', '=', 'posted'),
        ]

        move_lines = self.env['account.move.line'].search(domain)

        aging = {
            'current': 0.0,      # 0-30 gün
            'days_30_60': 0.0,   # 31-60 gün
            'days_60_90': 0.0,   # 61-90 gün
            'over_90': 0.0,      # 90+ gün
            'total': 0.0,
        }

        for ml in move_lines:
            due_date = ml.date_maturity or ml.date
            days_overdue = (today - due_date).days
            amount = ml.amount_residual

            if days_overdue <= 30:
                aging['current'] += amount
            elif days_overdue <= 60:
                aging['days_30_60'] += amount
            elif days_overdue <= 90:
                aging['days_60_90'] += amount
            else:
                aging['over_90'] += amount

            aging['total'] += amount

        return aging

    def action_preview(self):
        """
        Önizleme - Satırları wizard'a yükle
        """
        self.ensure_one()

        # Mevcut satırları temizle
        self.line_ids.unlink()

        lines_to_create = []

        for partner in self.partner_ids:
            partner_data = self._prepare_statement_data(partner)

            # Açılış bakiyesi satırı
            if self.include_initial_balance and partner_data['opening_balance'] != 0:
                lines_to_create.append({
                    'wizard_id': self.id,
                    'partner_id': partner.id,
                    'date': self.date_from,
                    'move_name': '',
                    'ref': '',
                    'name': _('Açılış Bakiyesi'),
                    'date_maturity': False,
                    'debit': partner_data['opening_balance'] if partner_data['opening_balance'] > 0 else 0,
                    'credit': -partner_data['opening_balance'] if partner_data['opening_balance'] < 0 else 0,
                    'running_balance': partner_data['opening_balance'],
                    'is_opening': True,
                })

            # Hareket satırları
            for line in partner_data['lines']:
                lines_to_create.append({
                    'wizard_id': self.id,
                    'partner_id': partner.id,
                    'date': line['date'],
                    'move_name': line['move_name'],
                    'ref': line['ref'],
                    'name': line['name'],
                    'date_maturity': line['date_maturity'],
                    'debit': line['debit'],
                    'credit': line['credit'],
                    'running_balance': line['running_balance'],
                    'currency_id': line['currency_id'],
                    'amount_currency': line['amount_currency'],
                    'move_line_id': line['move_line_id'],
                    'is_opening': False,
                })

        if lines_to_create:
            self.env['coflow.customer.statement.line'].create(lines_to_create)

        # Aynı wizard'ı yeniden aç (önizleme görünsün)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'coflow.customer.statement.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': self.env.context,
        }

    def action_print_pdf(self):
        """
        PDF raporu oluştur
        """
        self.ensure_one()

        if not self.partner_ids:
            raise UserError(_('Lütfen en az bir müşteri seçin.'))

        data = {
            'wizard_id': self.id,
            'company_id': self.company_id.id,
            'partner_ids': self.partner_ids.ids,
            'date_from': self.date_from,
            'date_to': self.date_to,
            'move_state_filter': self.move_state_filter,
            'include_payments': self.include_payments,
            'payment_state_filter': self.payment_state_filter,
            'only_unreconciled': self.only_unreconciled,
            'show_foreign_currency': self.show_foreign_currency,
            'include_initial_balance': self.include_initial_balance,
            'group_by_partner': self.group_by_partner,
            'show_invoice_lines': self.show_invoice_lines,
        }

        return self.env.ref('coflow_customer_statement.action_report_customer_statement').report_action(self, data=data)

    def action_export_xlsx(self):
        """
        XLSX veya CSV export
        """
        self.ensure_one()

        if not self.partner_ids:
            raise UserError(_('Lütfen en az bir müşteri seçin.'))

        try:
            import xlsxwriter
            return self._export_xlsx()
        except ImportError:
            # xlsxwriter yoksa CSV fallback
            return self._export_csv()

    def _export_xlsx(self):
        """
        XLSX formatında export
        """
        import xlsxwriter

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # Formatlar
        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#4472C4',
            'font_color': 'white',
            'border': 1,
            'align': 'center',
        })
        date_format = workbook.add_format({'num_format': 'dd.mm.yyyy', 'border': 1})
        money_format = workbook.add_format({'num_format': '#,##0.00', 'border': 1})
        text_format = workbook.add_format({'border': 1})
        total_format = workbook.add_format({
            'bold': True,
            'bg_color': '#D9E1F2',
            'border': 1,
            'num_format': '#,##0.00',
        })

        for partner in self.partner_ids:
            partner_data = self._prepare_statement_data(partner)

            # Sheet adı (max 31 karakter)
            sheet_name = partner.name[:31] if partner.name else f'Partner_{partner.id}'
            worksheet = workbook.add_worksheet(sheet_name)

            # Kolon genişlikleri
            worksheet.set_column('A:A', 12)  # Tarih
            worksheet.set_column('B:B', 18)  # Belge No
            worksheet.set_column('C:C', 15)  # Referans
            worksheet.set_column('D:D', 40)  # Açıklama
            worksheet.set_column('E:E', 12)  # Vade
            worksheet.set_column('F:F', 15)  # Borç
            worksheet.set_column('G:G', 15)  # Alacak
            worksheet.set_column('H:H', 18)  # Bakiye

            # Başlık bilgileri
            worksheet.write(0, 0, f'Müşteri Ekstresi: {partner.name}', header_format)
            worksheet.merge_range(0, 0, 0, 7, f'Müşteri Ekstresi: {partner.name}', header_format)
            worksheet.write(1, 0, f'Dönem: {self.date_from} - {self.date_to}')
            worksheet.write(2, 0, f'Şirket: {self.company_id.name}')

            # Tablo başlıkları
            row = 4
            headers = ['Tarih', 'Belge No', 'Referans', 'Açıklama', 'Vade Tarihi', 'Borç', 'Alacak', 'Bakiye']
            for col, header in enumerate(headers):
                worksheet.write(row, col, header, header_format)

            row += 1

            # Açılış bakiyesi
            if self.include_initial_balance and partner_data['opening_balance'] != 0:
                worksheet.write(row, 0, self.date_from, date_format)
                worksheet.write(row, 1, '', text_format)
                worksheet.write(row, 2, '', text_format)
                worksheet.write(row, 3, 'Açılış Bakiyesi', text_format)
                worksheet.write(row, 4, '', text_format)
                worksheet.write(row, 5, partner_data['opening_balance'] if partner_data['opening_balance'] > 0 else 0, money_format)
                worksheet.write(row, 6, -partner_data['opening_balance'] if partner_data['opening_balance'] < 0 else 0, money_format)
                worksheet.write(row, 7, partner_data['opening_balance'], money_format)
                row += 1

            # Hareket satırları
            for line in partner_data['lines']:
                worksheet.write(row, 0, line['date'], date_format)
                worksheet.write(row, 1, line['move_name'], text_format)
                worksheet.write(row, 2, line['ref'], text_format)
                worksheet.write(row, 3, line['name'], text_format)
                worksheet.write(row, 4, line['date_maturity'] or '', date_format if line['date_maturity'] else text_format)
                worksheet.write(row, 5, line['debit'], money_format)
                worksheet.write(row, 6, line['credit'], money_format)
                worksheet.write(row, 7, line['running_balance'], money_format)
                row += 1

            # Toplamlar
            row += 1
            worksheet.write(row, 4, 'TOPLAM:', total_format)
            worksheet.write(row, 5, partner_data['total_debit'], total_format)
            worksheet.write(row, 6, partner_data['total_credit'], total_format)
            worksheet.write(row, 7, partner_data['closing_balance'], total_format)

        workbook.close()
        output.seek(0)

        # Dosya adı
        if len(self.partner_ids) == 1:
            filename = f"Musteri_Ekstresi_{self.partner_ids[0].name}_{self.date_from}_{self.date_to}.xlsx"
        else:
            filename = f"Musteri_Ekstresi_{self.date_from}_{self.date_to}.xlsx"

        # Attachment oluştur ve indir
        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }

    def _export_csv(self):
        """
        CSV fallback export (xlsxwriter yoksa)
        """
        import csv

        output = io.StringIO()
        writer = csv.writer(output, delimiter=';', quoting=csv.QUOTE_MINIMAL)

        # BOM for Excel UTF-8
        output.write('\ufeff')

        for partner in self.partner_ids:
            partner_data = self._prepare_statement_data(partner)

            # Başlık
            writer.writerow([f'Müşteri Ekstresi: {partner.name}'])
            writer.writerow([f'Dönem: {self.date_from} - {self.date_to}'])
            writer.writerow([f'Şirket: {self.company_id.name}'])
            writer.writerow([])

            # Tablo başlıkları
            writer.writerow(['Tarih', 'Belge No', 'Referans', 'Açıklama', 'Vade Tarihi', 'Borç', 'Alacak', 'Bakiye'])

            # Açılış bakiyesi
            if self.include_initial_balance and partner_data['opening_balance'] != 0:
                writer.writerow([
                    str(self.date_from),
                    '',
                    '',
                    'Açılış Bakiyesi',
                    '',
                    partner_data['opening_balance'] if partner_data['opening_balance'] > 0 else 0,
                    -partner_data['opening_balance'] if partner_data['opening_balance'] < 0 else 0,
                    partner_data['opening_balance'],
                ])

            # Satırlar
            for line in partner_data['lines']:
                writer.writerow([
                    str(line['date']),
                    line['move_name'],
                    line['ref'],
                    line['name'],
                    str(line['date_maturity']) if line['date_maturity'] else '',
                    line['debit'],
                    line['credit'],
                    line['running_balance'],
                ])

            # Toplamlar
            writer.writerow([])
            writer.writerow(['', '', '', '', 'TOPLAM:', partner_data['total_debit'], partner_data['total_credit'], partner_data['closing_balance']])
            writer.writerow([])
            writer.writerow([])

        # Dosya adı
        if len(self.partner_ids) == 1:
            filename = f"Musteri_Ekstresi_{self.partner_ids[0].name}_{self.date_from}_{self.date_to}.csv"
        else:
            filename = f"Musteri_Ekstresi_{self.date_from}_{self.date_to}.csv"

        # Attachment oluştur
        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'type': 'binary',
            'datas': base64.b64encode(output.getvalue().encode('utf-8')),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'text/csv',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }

    def action_send_email(self):
        """
        E-posta ile gönder
        """
        self.ensure_one()

        if not self.partner_ids:
            raise UserError(_('Lütfen en az bir müşteri seçin.'))

        template = self.env.ref('coflow_customer_statement.email_template_customer_statement', raise_if_not_found=False)

        if not template:
            raise UserError(_('E-posta şablonu bulunamadı.'))

        for partner in self.partner_ids:
            if not partner.email:
                continue

            # Her partner için ayrı PDF oluştur
            single_wizard = self.copy({
                'partner_ids': [(6, 0, [partner.id])],
            })

            # PDF oluştur
            pdf_content, _unused = self.env['ir.actions.report']._render_qweb_pdf(
                'coflow_customer_statement.action_report_customer_statement',
                single_wizard.ids,
                data={'wizard_id': single_wizard.id}
            )

            # Attachment oluştur
            filename = f"Musteri_Ekstresi_{partner.name}_{self.date_from}_{self.date_to}.pdf"
            attachment = self.env['ir.attachment'].create({
                'name': filename,
                'type': 'binary',
                'datas': base64.b64encode(pdf_content),
                'res_model': 'res.partner',
                'res_id': partner.id,
                'mimetype': 'application/pdf',
            })

            # E-posta gönder
            template.with_context(
                default_attachment_ids=[(4, attachment.id)],
                default_partner_id=partner.id,
                wizard=self,
            ).send_mail(partner.id, force_send=True)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Başarılı'),
                'message': _('E-postalar gönderildi.'),
                'type': 'success',
                'sticky': False,
            }
        }


class CustomerStatementLine(models.TransientModel):
    _name = 'coflow.customer.statement.line'
    _description = 'Müşteri Ekstresi Satırı'
    _order = 'partner_id, date, id'

    wizard_id = fields.Many2one(
        'coflow.customer.statement.wizard',
        string='Wizard',
        ondelete='cascade',
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Müşteri',
    )
    date = fields.Date(string='Tarih')
    move_name = fields.Char(string='Belge No')
    ref = fields.Char(string='Referans')
    name = fields.Char(string='Açıklama')
    date_maturity = fields.Date(string='Vade Tarihi')
    debit = fields.Float(string='Borç', digits='Account')
    credit = fields.Float(string='Alacak', digits='Account')
    running_balance = fields.Float(string='Bakiye', digits='Account')
    currency_id = fields.Many2one('res.currency', string='Döviz')
    amount_currency = fields.Float(string='Döviz Tutarı', digits='Account')
    move_line_id = fields.Many2one('account.move.line', string='Muhasebe Satırı')
    is_opening = fields.Boolean(string='Açılış Satırı', default=False)

    def action_open_move(self):
        """
        İlgili muhasebe fişini aç
        """
        self.ensure_one()
        if self.move_line_id:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'account.move',
                'res_id': self.move_line_id.move_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        return False
