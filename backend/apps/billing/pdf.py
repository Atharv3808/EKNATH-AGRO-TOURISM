from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .models import Invoice, InvoiceTemplateConfig, InvoiceType

_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_FONTS_REGISTERED = False


def _register_bilingual_fonts() -> tuple[str, str]:
    """Register a Unicode font with Devanagari (Marathi) + Latin + Rupee glyphs."""
    global _FONT_REGULAR, _FONT_BOLD, _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return _FONT_REGULAR, _FONT_BOLD

    candidates = [
        (
            str(Path(__file__).resolve().parent / "fonts" / "NotoSansDevanagari-Regular.ttf"),
            str(Path(__file__).resolve().parent / "fonts" / "NotoSansDevanagari-Bold.ttf"),
            0,
            0,
        ),
        (
            r"C:\Windows\Fonts\Nirmala.ttc",
            r"C:\Windows\Fonts\Nirmala.ttc",
            0,
            1,
        ),
        (
            "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
            "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
            0,
            1,
        ),
        (
            "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
            "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
            0,
            1,
        ),
        (
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
            0,
            0,
        ),
    ]

    for reg_path, bold_path, reg_idx, bold_idx in candidates:
        if Path(reg_path).exists():
            try:
                pdfmetrics.registerFont(TTFont("EknathUnicode", reg_path, subfontIndex=reg_idx))
                if Path(bold_path).exists():
                    try:
                        pdfmetrics.registerFont(
                            TTFont("EknathUnicode-Bold", bold_path, subfontIndex=bold_idx)
                        )
                        _FONT_BOLD = "EknathUnicode-Bold"
                    except Exception:
                        _FONT_BOLD = "EknathUnicode"
                else:
                    _FONT_BOLD = "EknathUnicode"
                _FONT_REGULAR = "EknathUnicode"
                pdfmetrics.registerFontFamily(
                    "EknathUnicode",
                    normal=_FONT_REGULAR,
                    bold=_FONT_BOLD,
                )
                break
            except Exception:
                continue

    _FONTS_REGISTERED = True
    return _FONT_REGULAR, _FONT_BOLD


def _format_inr(value: Decimal | str | int | float | None) -> str:
    """Format a numeric amount using Indian comma grouping (e.g., 1,42,800.00)."""
    try:
        dec = Decimal(str(value or "0.00")).quantize(Decimal("0.01"))
    except Exception:
        return "0.00"
    sign = "-" if dec < 0 else ""
    dec = abs(dec)
    integer_part, frac_part = f"{dec:.2f}".split(".")
    if len(integer_part) > 3:
        last3 = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted_int = ",".join(reversed(groups)) + "," + last3
    else:
        formatted_int = integer_part
    return f"{sign}{formatted_int}.{frac_part}"


def _safe_hex_color(value: str | None, fallback: str = "#7F1D1D") -> colors.Color:
    try:
        if value and value.startswith("#") and len(value) in (4, 7):
            return colors.HexColor(value)
    except Exception:
        pass
    return colors.HexColor(fallback)


def _load_image_flowable(path_str: str | None, max_w_mm: float, max_h_mm: float):
    if not path_str or not Path(path_str).exists():
        return None
    try:
        from PIL import Image as PILImage

        with PILImage.open(path_str) as im:
            w, h = im.size
        if w <= 0 or h <= 0:
            return None
        ratio = min((max_w_mm * mm) / w, (max_h_mm * mm) / h)
        return RLImage(path_str, width=w * ratio, height=h * ratio)
    except Exception:
        return None


def generate_invoice_pdf_bytes(invoice: Invoice) -> bytes:
    """Generate an A4 portrait PDF matching the reference invoice & saved template snapshot."""
    font_reg, font_bold = _register_bilingual_fonts()

    # Use historical snapshot for issued invoices; live active template for drafts
    if getattr(invoice, "template_snapshot", None):
        cfg = dict(invoice.template_snapshot)
    else:
        cfg = InvoiceTemplateConfig.get_active().to_snapshot()

    margin_map = {"compact": 10 * mm, "normal": 13 * mm, "relaxed": 17 * mm}
    margin = margin_map.get(cfg.get("page_margin", "normal"), 13 * mm)
    content_width = A4[0] - (2 * margin)

    size_delta = {"sm": -0.8, "md": 0.0, "lg": 0.8}.get(cfg.get("font_size", "md"), 0.0)
    base_fs = 8.8 + size_delta

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=margin,
        leftMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
    )

    ink_primary = colors.HexColor("#111827")
    ink_secondary = colors.HexColor("#6B7280")
    accent = _safe_hex_color(cfg.get("primary_color"), "#7F1D1D")
    border_col = (
        colors.HexColor("#D1D5DB")
        if cfg.get("border_style", "classic") == "classic"
        else colors.HexColor("#ECEEF2")
    )
    cream_tint = colors.HexColor("#FFFBF5")
    soft_bg = colors.HexColor("#F9FAFB")

    align_map = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT}
    biz_align = align_map.get(cfg.get("business_name_alignment", "center"), TA_CENTER)

    style_mr = ParagraphStyle(
        "BizMr", fontName=font_bold, fontSize=12 + size_delta, leading=16, alignment=biz_align, textColor=ink_primary
    )
    style_en = ParagraphStyle(
        "BizEn", fontName=font_bold, fontSize=14 + size_delta, leading=18, alignment=biz_align, textColor=accent
    )
    style_meta = ParagraphStyle(
        "BizMeta", fontName=font_reg, fontSize=8.5 + size_delta, leading=12.5, alignment=biz_align, textColor=ink_secondary
    )
    style_body = ParagraphStyle(
        "Body", fontName=font_reg, fontSize=base_fs, leading=12.5, alignment=TA_LEFT, textColor=ink_primary
    )
    style_body_right = ParagraphStyle(
        "BodyRight", parent=style_body, alignment=TA_RIGHT
    )
    style_body_center = ParagraphStyle(
        "BodyCenter", parent=style_body, alignment=TA_CENTER
    )
    style_muted = ParagraphStyle(
        "Muted", fontName=font_reg, fontSize=7.5 + size_delta, leading=10.5, alignment=TA_LEFT, textColor=ink_secondary
    )

    elements = []

    # 1. Business Header (with Logo Area)
    logo_dim_map = {"sm": (22, 16), "md": (30, 22), "lg": (38, 28)}
    lw, lh = logo_dim_map.get(cfg.get("logo_size", "md"), (30, 22))
    logo_flow = _load_image_flowable(cfg.get("logo_path"), lw, lh) if cfg.get("show_logo", True) else None

    header_lines = []
    if cfg.get("show_marathi_name", True) and cfg.get("business_name_mr"):
        header_lines.append(Paragraph(escape(cfg["business_name_mr"]), style_mr))
    header_lines.append(Paragraph(escape(cfg.get("business_name_en", "EKNATH AGRO TOURISM, LONAND")), style_en))
    header_lines.append(
        Paragraph(
            f"<font color='#111827'><b>{escape(cfg.get('legal_entity_name', 'SHELKE UDAYOG SAMUHA LONAND'))}</b></font><br/>"
            f"{escape(cfg.get('address', ''))}<br/>"
            f"Mobile: {escape(cfg.get('mobile', '8689800199'))}"
            + (f" &nbsp;|&nbsp; Email: {escape(cfg['email'])}" if cfg.get("email") else ""),
            style_meta,
        )
    )

    if logo_flow and cfg.get("header_layout", "classic_split") != "centered":
        logo_cell = logo_flow
        if cfg.get("logo_alignment") == "right":
            hdr_table = Table([[header_lines, logo_cell]], colWidths=[content_width - 38 * mm, 38 * mm])
        else:
            hdr_table = Table([[logo_cell, header_lines]], colWidths=[38 * mm, content_width - 38 * mm])
        hdr_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("PADDING", (0, 0), (-1, -1), 2)]))
        elements.append(hdr_table)
    else:
        if logo_flow:
            logo_flow.hAlign = cfg.get("logo_alignment", "center").upper()
            elements.append(logo_flow)
            elements.append(Spacer(1, 2 * mm))
        for item in header_lines:
            elements.append(item)

    elements.append(Spacer(1, 2.5 * mm))
    elements.append(HRFlowable(width="100%", thickness=1.2, color=accent))
    elements.append(Spacer(1, 2 * mm))

    # 2. Prominent Centered Invoice Title Banner
    inv_title = cfg.get("invoice_title", "TAX INVOICE / कर बीजक")
    if invoice.invoice_type == InvoiceType.CREDIT_NOTE:
        inv_title = "CREDIT NOTE / जमा चिठ्ठी"
    elif invoice.invoice_type == InvoiceType.DEBIT_NOTE:
        inv_title = "DEBIT NOTE / नावे चिठ्ठी"

    banner = Table(
        [[Paragraph(f"<b>{escape(inv_title)}</b>", ParagraphStyle("Banner", fontName=font_bold, fontSize=11 + size_delta, alignment=TA_CENTER, textColor=colors.white))]],
        colWidths=[76 * mm],
    )
    banner.hAlign = "CENTER"
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), accent),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    elements.append(banner)
    elements.append(Spacer(1, 3.5 * mm))

    # 3. Customer & Invoice Metadata + GSTIN Pill Bar
    cust = invoice.customer
    cust_addr_parts = [p for p in [cust.address, cust.city, cust.state] if p]
    cust_addr = ", ".join(cust_addr_parts) if cust_addr_parts else "-"
    inv_no = invoice.invoice_number or invoice.draft_reference
    inv_date = invoice.invoice_date.strftime("%d/%m/%Y")

    left_meta = f"<b>Customer Name :</b> {escape(cust.name)}<br/>"
    if cfg.get("show_customer_address", True):
        left_meta += f"<b>Address :</b> {escape(cust_addr)}<br/>"
    if cust.mobile:
        left_meta += f"<b>Mobile :</b> {escape(cust.mobile)}"

    right_meta = (
        f"<b>Invoice No. :</b> {escape(inv_no)}<br/>"
        f"<b>Invoice Date :</b> {escape(inv_date)}<br/>"
        f"<b>Place of Supply :</b> {escape(invoice.place_of_supply_state)} ({escape(invoice.place_of_supply_state_code)})"
    )

    meta_table = Table(
        [[Paragraph(left_meta, style_body), Paragraph(right_meta, style_body)]],
        colWidths=[content_width * 0.60, content_width * 0.40],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("LINEBEFORE", (1, 0), (1, 0), 0.75, border_col),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 2.5 * mm))

    # GSTIN Bar (matching reference image)
    our_gstin_text = f"<b>Our GSTIN :</b> {escape(cfg.get('gstin', '27ADGFS3125H1Z4'))}"
    if cfg.get("pan_number"):
        our_gstin_text += f" &nbsp;|&nbsp; <b>PAN No. :</b> {escape(cfg['pan_number'])}"

    gstin_cells = [Paragraph(our_gstin_text, style_body)]
    gstin_widths = [content_width]
    if cfg.get("show_customer_gstin", True):
        gstin_cells.append(
            Paragraph(f"<b>Customer GSTIN :</b> {escape(cust.gstin or 'Unregistered')}", style_body)
        )
        gstin_widths = [content_width * 0.58, content_width * 0.42]

    gstin_bar = Table([gstin_cells], colWidths=gstin_widths)
    gstin_bar.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), cream_tint),
                ("BOX", (0, 0), (-1, -1), 0.6, border_col),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, border_col),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(gstin_bar)
    elements.append(Spacer(1, 3.5 * mm))

    # 4. Items Table
    th_color = colors.white if cfg.get("table_header_style", "solid") == "solid" else ink_primary
    th_bg = accent if cfg.get("table_header_style", "solid") == "solid" else cream_tint
    style_th = ParagraphStyle("TH", fontName=font_bold, fontSize=base_fs, leading=11, alignment=TA_LEFT, textColor=th_color)
    style_th_c = ParagraphStyle("THC", parent=style_th, alignment=TA_CENTER)
    style_th_r = ParagraphStyle("THR", parent=style_th, alignment=TA_RIGHT)

    if cfg.get("use_bilingual_table_headers", True):
        headers = ["अ.क्र.", "सेवेचा तपशील", "प्रमाण", "दर ₹", "करासह रक्कम ₹"]
    else:
        headers = ["Sr. No.", "Description", "Qty", "Rate (₹)", "Incl. GST (₹)"]

    rows = [
        [
            Paragraph(headers[0], style_th_c),
            Paragraph(headers[1], style_th),
            Paragraph(headers[2], style_th_r),
            Paragraph(headers[3], style_th_r),
            Paragraph(headers[4], style_th_r),
        ]
    ]

    for idx, item in enumerate(invoice.items.all(), start=1):
        meta_bits = []
        if cfg.get("show_sac_code", True) and item.sac_code:
            meta_bits.append(f"SAC: {escape(item.sac_code)}")
        meta_bits.append(f"GST: {item.gst_rate}%")
        if item.igst_amount:
            meta_bits.append(f"IGST: Rs {_format_inr(item.igst_amount)}")
        else:
            meta_bits.append(f"CGST: Rs {_format_inr(item.cgst_amount)}")
            meta_bits.append(f"SGST: Rs {_format_inr(item.sgst_amount)}")
        desc_html = f"<b>{escape(item.description)}</b><br/><font size='7.2' color='#6B7280'>{' • '.join(meta_bits)}</font>"
        rows.append(
            [
                Paragraph(str(idx), style_body_center),
                Paragraph(desc_html, style_body),
                Paragraph(f"{item.quantity}", style_body_right),
                Paragraph(f"₹{_format_inr(item.unit_price)}", style_body_right),
                Paragraph(f"₹{_format_inr(item.line_total)}", style_body_right),
            ]
        )

    items_table = Table(
        rows,
        colWidths=[15 * mm, content_width - 89 * mm, 20 * mm, 25 * mm, 29 * mm],
        repeatRows=1,
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), th_bg),
                ("GRID", (0, 0), (-1, -1), 0.6, border_col),
                ("BOX", (0, 0), (-1, -1), 0.9, accent),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, 4 * mm))

    # 5. Lower Two-Column Summary (Left: Bank Details + Payment Summary; Right: GST Breakdown + Amount in Words)
    left_blocks = []
    if cfg.get("show_bank_details", True):
        bank_html = (
            f"<font color='{accent.hexval()}'><b>Bank Details :</b></font><br/>"
            f"<b>Bank :</b> {escape(cfg.get('bank_name') or '-')}<br/>"
            f"<b>Account Name :</b> {escape(cfg.get('bank_account_name') or '-')}<br/>"
            f"<b>Current A/c No. :</b> {escape(cfg.get('bank_account_number') or '-')}<br/>"
            f"<b>IFSC :</b> {escape(cfg.get('bank_ifsc') or '-')}"
        )
        bank_box = Table([[Paragraph(bank_html, style_body)]], colWidths=[content_width * 0.48])
        bank_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), cream_tint),
                    ("BOX", (0, 0), (-1, -1), 0.6, border_col),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        left_blocks.append(bank_box)
        left_blocks.append(Spacer(1, 3 * mm))

    if cfg.get("show_payment_summary", True):
        settled = invoice.advance_received + invoice.paid_amount
        pay_rows = [
            [Paragraph("<b>Payment Summary</b>", ParagraphStyle("PS", parent=style_th, textColor=colors.white)), ""],
            [Paragraph("Total Bill Amount", style_body), Paragraph(f"₹ {_format_inr(invoice.grand_total)}", style_body_right)],
            [Paragraph("Advance / Paid", style_body), Paragraph(f"₹ {_format_inr(settled)}", style_body_right)],
            [
                Paragraph("<b>Balance Amount Due</b>", ParagraphStyle("BD", parent=style_body, textColor=colors.white)),
                Paragraph(f"<b>₹ {_format_inr(invoice.balance_due)}</b>", ParagraphStyle("BDR", parent=style_body_right, textColor=colors.white)),
            ],
        ]
        pay_tbl = Table(pay_rows, colWidths=[content_width * 0.27, content_width * 0.21])
        pay_tbl.setStyle(
            TableStyle(
                [
                    ("SPAN", (0, 0), (1, 0)),
                    ("BACKGROUND", (0, 0), (1, 0), accent),
                    ("BACKGROUND", (0, 3), (1, 3), accent),
                    ("BOX", (0, 0), (-1, -1), 0.7, accent),
                    ("INNERGRID", (0, 1), (-1, 2), 0.5, border_col),
                    ("PADDING", (0, 0), (-1, -1), 4.5),
                ]
            )
        )
        left_blocks.append(pay_tbl)

    # Right column: GST Breakdown + Amount in Words
    right_blocks = []
    gst_rows = [
        [Paragraph("Taxable Amount", style_body), Paragraph(f"₹ {_format_inr(invoice.taxable_amount)}", style_body_right)],
        [Paragraph("CGST", style_body), Paragraph(f"₹ {_format_inr(invoice.cgst_amount)}", style_body_right)],
        [Paragraph("SGST", style_body), Paragraph(f"₹ {_format_inr(invoice.sgst_amount)}", style_body_right)],
        [Paragraph("IGST", style_body), Paragraph(f"₹ {_format_inr(invoice.igst_amount)}", style_body_right)],
        [
            Paragraph("<b>Grand Total</b>", ParagraphStyle("GT", parent=style_body, textColor=colors.white)),
            Paragraph(f"<b>₹ {_format_inr(invoice.grand_total)}</b>", ParagraphStyle("GTR", parent=style_body_right, textColor=colors.white)),
        ],
    ]
    gst_tbl = Table(gst_rows, colWidths=[content_width * 0.24, content_width * 0.24])
    gst_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 4), (1, 4), accent),
                ("BOX", (0, 0), (-1, -1), 0.7, border_col),
                ("INNERGRID", (0, 0), (-1, 3), 0.5, border_col),
                ("PADDING", (0, 0), (-1, -1), 4.5),
            ]
        )
    )
    right_blocks.append(gst_tbl)
    right_blocks.append(Spacer(1, 3 * mm))

    if cfg.get("show_amount_in_words", True):
        words_box = Table(
            [[Paragraph(f"<b>Amount in Words :</b><br/><i>{escape(invoice.amount_in_words or '-')}</i>", style_body)]],
            colWidths=[content_width * 0.48],
        )
        words_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), soft_bg),
                    ("BOX", (0, 0), (-1, -1), 0.6, border_col),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        right_blocks.append(words_box)

    lower_grid = Table([[left_blocks, right_blocks]], colWidths=[content_width * 0.50, content_width * 0.50])
    lower_grid.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("PADDING", (0, 0), (-1, -1), 0)]))
    elements.append(lower_grid)
    elements.append(Spacer(1, 4 * mm))

    # Payment Mode & Terms
    if cfg.get("show_payment_details", True):
        pm_text = invoice.payment_mode_summary or "Cash / UPI / Bank"
        elements.append(Paragraph(f"<b>Payment Mode :</b> {escape(pm_text)}", style_body))
    if cfg.get("show_terms_and_conditions", False) and (invoice.terms_and_conditions or cfg.get("terms_and_conditions")):
        terms = invoice.terms_and_conditions or cfg.get("terms_and_conditions", "")
        elements.append(Spacer(1, 2 * mm))
        elements.append(Paragraph(f"<b>Terms &amp; Conditions:</b> {escape(terms)}", style_muted))

    elements.append(Spacer(1, 6 * mm))

    # 6. Footer & Authorized Signature
    footer_lines = "<br/>".join(escape(line) for line in (cfg.get("footer_text") or "").splitlines() if line.strip())
    footer_para = Paragraph(footer_lines or "एकनाथ ॲग्रो टुरिजम, लोणंद", style_body)

    sig_cells = [footer_para]
    if cfg.get("show_authorized_signature", True):
        sig_flow = []
        sig_flow.append(
            Paragraph(
                f"For <b>{escape(cfg.get('business_name_en', 'EKNATH AGRO TOURISM, LONAND'))}</b>",
                style_body_right if cfg.get("signature_position", "right") == "right" else style_body,
            )
        )
        sig_img = _load_image_flowable(cfg.get("signature_image_path"), 34, 14)
        if sig_img:
            sig_img.hAlign = "RIGHT" if cfg.get("signature_position", "right") == "right" else "LEFT"
            sig_flow.append(Spacer(1, 1.5 * mm))
            sig_flow.append(sig_img)
        else:
            sig_flow.append(Spacer(1, 9 * mm))
        sig_flow.append(
            Paragraph(
                f"<b>{escape(cfg.get('authorized_signatory_label', 'अधिकृत स्वाक्षरी / Authorised Signatory'))}</b>",
                style_body_right if cfg.get("signature_position", "right") == "right" else style_body,
            )
        )
        if cfg.get("signature_position", "right") == "left":
            footer_tbl = Table([[sig_flow, footer_para]], colWidths=[content_width * 0.50, content_width * 0.50])
        else:
            footer_tbl = Table([[footer_para, sig_flow]], colWidths=[content_width * 0.52, content_width * 0.48])
    else:
        footer_tbl = Table([[footer_para]], colWidths=[content_width])

    footer_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 0.75, border_col),
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(footer_tbl)

    doc.build(elements)
    return buffer.getvalue()
