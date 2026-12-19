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

# Modern corporate slate & golden-amber palette matching the uploaded design
_SLATE = colors.HexColor("#333C48")
_SLATE_DARK = colors.HexColor("#262E38")
_GOLD = colors.HexColor("#F5B841")
_BORDER = colors.HexColor("#3D4652")
_TEXT_MAIN = colors.HexColor("#262E38")
_TEXT_MUTED = colors.HexColor("#64748B")
_LIGHT_LINE = colors.HexColor("#E2E8F0")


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


def _draw_page_chrome(canvas, doc, cfg: dict, font_reg: str, font_bold: str):
    """Draw the signature golden bars, layered quarter-circle corner arcs, and contact footer."""
    page_w, page_h = A4
    bar_h = 3.2 * mm

    canvas.saveState()

    # White background
    canvas.setFillColor(colors.white)
    canvas.rect(0, 0, page_w, page_h, stroke=0, fill=1)

    # Top-right layered vector arcs (clipped cleanly below the top gold bar)
    canvas.saveState()
    top_clip = canvas.beginPath()
    top_clip.rect(page_w - 75 * mm, page_h - bar_h - 42 * mm, 75 * mm, 42 * mm)
    canvas.clipPath(top_clip, stroke=0, fill=0)
    canvas.setLineWidth(1.5)
    canvas.setStrokeColor(colors.white)
    top_y = page_h - bar_h
    canvas.setFillColor(_GOLD)
    canvas.circle(page_w - 22 * mm, top_y + 4 * mm, 32 * mm, stroke=0, fill=1)
    canvas.setFillColor(_SLATE)
    canvas.circle(page_w - 37 * mm, top_y + 8 * mm, 30 * mm, stroke=1, fill=1)
    canvas.setFillColor(_GOLD)
    canvas.circle(page_w - 8 * mm, top_y - 6 * mm, 25 * mm, stroke=1, fill=1)
    canvas.setFillColor(_SLATE_DARK)
    canvas.circle(page_w - 5 * mm, top_y + 3 * mm, 27 * mm, stroke=1, fill=1)
    canvas.restoreState()

    # Bottom-left layered vector arcs (clipped cleanly above the bottom gold bar)
    canvas.saveState()
    bot_clip = canvas.beginPath()
    bot_clip.rect(0, bar_h, 78 * mm, 42 * mm)
    canvas.clipPath(bot_clip, stroke=0, fill=0)
    canvas.setLineWidth(1.5)
    canvas.setStrokeColor(colors.white)
    canvas.setFillColor(_GOLD)
    canvas.circle(19 * mm, bar_h + 1 * mm, 34 * mm, stroke=0, fill=1)
    canvas.setFillColor(_SLATE)
    canvas.circle(33 * mm, bar_h - 4 * mm, 31 * mm, stroke=1, fill=1)
    canvas.setFillColor(_SLATE_DARK)
    canvas.circle(2 * mm, bar_h, 24 * mm, stroke=1, fill=1)
    canvas.setFillColor(_GOLD)
    canvas.circle(40 * mm, bar_h - 7 * mm, 20 * mm, stroke=1, fill=1)
    canvas.restoreState()

    # Top and bottom thin golden accent bars
    canvas.setFillColor(_GOLD)
    canvas.rect(0, page_h - bar_h, page_w, bar_h, stroke=0, fill=1)
    canvas.rect(0, 0, page_w, bar_h, stroke=0, fill=1)

    # Bottom-right clean contact strip (only configured values)
    mobile = (cfg.get("mobile") or "").strip()
    email = (cfg.get("email") or "").strip()
    address = (cfg.get("address") or "").strip()

    contact_x1 = 82 * mm
    contact_x2 = 140 * mm
    row1_y = 18 * mm
    row2_y = 11 * mm

    def _dot_label(x: float, y: float, badge: str, text: str, max_chars: int = 58):
        if not text:
            return
        canvas.setFillColor(_SLATE)
        canvas.circle(x + 2 * mm, y + 1 * mm, 2.1 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont(font_bold, 5.2)
        canvas.drawCentredString(x + 2 * mm, y - 0.5 * mm, badge)
        canvas.setFillColor(_TEXT_MUTED)
        canvas.setFont(font_reg, 7.2)
        display = text if len(text) <= max_chars else text[: max_chars - 1] + "…"
        canvas.drawString(x + 5.8 * mm, y - 0.8 * mm, display)

    if mobile:
        _dot_label(contact_x1, row1_y, "P", mobile, 26)
    if email:
        _dot_label(contact_x2, row1_y, "M", email, 34)
    if address:
        _dot_label(contact_x1, row2_y, "A", address, 74)

    canvas.restoreState()


def generate_invoice_pdf_bytes(invoice: Invoice, lang: str = "en") -> bytes:
    """Generate an A4 portrait PDF matching the modern slate & golden-amber invoice design."""
    font_reg, font_bold = _register_bilingual_fonts()
    is_mr = lang == "mr"
    from .utils import amount_to_marathi_words

    # Use historical snapshot for issued invoices; live active template for drafts
    if getattr(invoice, "template_snapshot", None):
        cfg = dict(invoice.template_snapshot)
    else:
        cfg = InvoiceTemplateConfig.get_active().to_snapshot()

    left_margin = 16 * mm
    right_margin = 16 * mm
    top_margin = 18 * mm
    bottom_margin = 30 * mm
    content_width = A4[0] - left_margin - right_margin

    size_delta = {"sm": -0.6, "md": 0.0, "lg": 0.6}.get(cfg.get("font_size", "md"), 0.0)
    base_fs = 8.4 + size_delta

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=right_margin,
        leftMargin=left_margin,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
    )

    style_brand = ParagraphStyle(
        "Brand", fontName=font_bold, fontSize=15 + size_delta, leading=19, alignment=TA_LEFT, textColor=_SLATE
    )
    style_brand_mr = ParagraphStyle(
        "BrandMr", fontName=font_bold, fontSize=10 + size_delta, leading=14, alignment=TA_LEFT, textColor=_TEXT_MUTED
    )
    style_tagline = ParagraphStyle(
        "Tagline", fontName=font_reg, fontSize=6.8 + size_delta, leading=9.5, alignment=TA_LEFT, textColor=_TEXT_MUTED
    )
    style_title = ParagraphStyle(
        "InvTitle", fontName=font_reg, fontSize=24 + size_delta, leading=28, alignment=TA_RIGHT, textColor=_SLATE
    )
    style_body = ParagraphStyle(
        "Body", fontName=font_reg, fontSize=base_fs, leading=12, alignment=TA_LEFT, textColor=_TEXT_MAIN
    )
    style_body_b = ParagraphStyle(
        "BodyB", parent=style_body, fontName=font_bold
    )
    style_body_r = ParagraphStyle(
        "BodyR", parent=style_body, alignment=TA_RIGHT
    )
    style_body_c = ParagraphStyle(
        "BodyC", parent=style_body, alignment=TA_CENTER
    )
    style_muted = ParagraphStyle(
        "Muted", fontName=font_reg, fontSize=7.2 + size_delta, leading=10, alignment=TA_LEFT, textColor=_TEXT_MUTED
    )
    style_th = ParagraphStyle(
        "TH", fontName=font_bold, fontSize=base_fs, leading=11, alignment=TA_LEFT, textColor=colors.white
    )
    style_th_c = ParagraphStyle("THC", parent=style_th, alignment=TA_CENTER)
    style_th_r = ParagraphStyle("THR", parent=style_th, alignment=TA_RIGHT)

    elements = []

    # 1. Brand Header (Left side; right corner cleared for vector arcs)
    logo_flow = _load_image_flowable(cfg.get("logo_path"), 18, 16) if cfg.get("show_logo", True) else None
    brand_stack = [Paragraph(escape(cfg.get("business_name_en", "Eknath Agro Tourism")), style_brand)]
    if cfg.get("show_marathi_name", True) and cfg.get("business_name_mr"):
        brand_stack.append(Paragraph(escape(cfg["business_name_mr"]), style_brand_mr))
    if cfg.get("legal_entity_name"):
        brand_stack.append(Paragraph(escape(cfg["legal_entity_name"].upper()), style_tagline))

    if logo_flow:
        hdr_tbl = Table([[logo_flow, brand_stack]], colWidths=[21 * mm, content_width - 78 * mm])
        hdr_tbl.hAlign = "LEFT"
        hdr_tbl.setStyle(
            TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("PADDING", (0, 0), (-1, -1), 0)])
        )
        elements.append(hdr_tbl)
    else:
        badge = Table(
            [[Paragraph("<b>EA</b>", ParagraphStyle("EA", fontName=font_bold, fontSize=11, alignment=TA_CENTER, textColor=_SLATE))]],
            colWidths=[12 * mm],
            rowHeights=[12 * mm],
        )
        badge.setStyle(
            TableStyle(
                [
                    ("BOX", (0, 0), (-1, -1), 1.6, _SLATE),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ]
            )
        )
        hdr_tbl = Table([[badge, brand_stack]], colWidths=[16 * mm, content_width - 73 * mm])
        hdr_tbl.hAlign = "LEFT"
        hdr_tbl.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (0, 0), 0),
                    ("LEFTPADDING", (1, 0), (1, 0), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        elements.append(hdr_tbl)

    elements.append(Spacer(1, 10 * mm))

    # 2. Invoice To (Left) & INVOICE Title + Meta (Right)
    cust = invoice.customer
    snap = invoice.customer_snapshot or {}
    cust_name = snap.get("name") or cust.name
    cust_mobile = snap.get("mobile") or cust.mobile
    cust_gstin = snap["gstin"] if "gstin" in snap else (cust.gstin or "")
    if "address" in snap:
        cust_addr = snap["address"] or ""
    else:
        cust_addr_parts = [p for p in [cust.address, cust.city, cust.state] if p]
        cust_addr = ", ".join(cust_addr_parts)

    inv_no = invoice.invoice_number or invoice.draft_reference
    inv_date = invoice.invoice_date.strftime("%d / %m / %Y")

    inv_title = "कर बीजक" if is_mr else "INVOICE"
    if invoice.invoice_type == InvoiceType.CREDIT_NOTE:
        inv_title = "जमा चिठ्ठी" if is_mr else "CREDIT NOTE"
    elif invoice.invoice_type == InvoiceType.DEBIT_NOTE:
        inv_title = "नावे चिठ्ठी" if is_mr else "DEBIT NOTE"

    left_meta_lines = [
        f"<b>{'ग्राहक :' if is_mr else 'Invoice to:'}</b>",
        f"<font size='{10.5 + size_delta}'><b>{escape(cust_name)}</b></font>",
    ]
    if cfg.get("show_customer_address", True) and cust_addr:
        left_meta_lines.append(f"<font color='#64748B'>{escape(cust_addr)}</font>")
    if cust_mobile:
        left_meta_lines.append(f"<b>{'मोबाईल:' if is_mr else 'Phone:'}</b> {escape(cust_mobile)}")
    if cfg.get("show_customer_gstin", True) and cust_gstin:
        left_meta_lines.append(f"<b>{'ग्राहक GSTIN:' if is_mr else 'Customer GSTIN:'}</b> {escape(cust_gstin)}")

    meta_rows = [
        [Paragraph(f"<b>{'बिल क्र.' if is_mr else 'Invoice #'}</b>", style_body), Paragraph(escape(inv_no), style_body_r)],
        [Paragraph(f"<b>{'दिनांक' if is_mr else 'Date'}</b>", style_body), Paragraph(escape(inv_date), style_body_r)],
        [Paragraph(f"<b>{'पुरवठा राज्य' if is_mr else 'Place of Supply'}</b>", style_body), Paragraph(f"{escape(invoice.place_of_supply_state)} ({escape(invoice.place_of_supply_state_code)})", style_body_r)],
    ]
    our_gstin = (cfg.get("gstin") or "").strip()
    if our_gstin:
        meta_rows.append([Paragraph("<b>GSTIN</b>", style_body), Paragraph(escape(our_gstin), style_body_r)])
    if (cfg.get("pan_number") or "").strip():
        meta_rows.append([Paragraph("<b>PAN</b>", style_body), Paragraph(escape(cfg["pan_number"].strip()), style_body_r)])

    meta_right_tbl = Table(meta_rows, colWidths=[26 * mm, 38 * mm])
    meta_right_tbl.hAlign = "RIGHT"
    meta_right_tbl.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )

    top_split = Table(
        [
            [
                Paragraph("<br/>".join(left_meta_lines), style_body),
                [Paragraph(escape(inv_title), style_title), Spacer(1, 2 * mm), meta_right_tbl],
            ]
        ],
        colWidths=[content_width * 0.56, content_width * 0.44],
    )
    top_split.setStyle(
        TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("PADDING", (0, 0), (-1, -1), 0)])
    )
    elements.append(top_split)
    elements.append(Spacer(1, 6 * mm))

    # 3. Items Table + Attached Totals Grid (exact column widths matching reference)
    col_no = content_width * 0.08
    col_desc = content_width * 0.44
    col_qty = content_width * 0.10
    col_price = content_width * 0.19
    col_total = content_width * 0.19
    col_widths = [col_no, col_desc, col_qty, col_price, col_total]

    headers = (
        ["क्र.", "सेवेचा तपशील", "प्रमाण", "दर", "एकूण"]
        if is_mr
        else ["No", "Item Description", "Qty", "Price", "Total"]
    )
    rows = [
        [
            Paragraph(headers[0], style_th_c),
            Paragraph(headers[1], style_th),
            Paragraph(headers[2], style_th_c),
            Paragraph(headers[3], style_th_r),
            Paragraph(headers[4], style_th_r),
        ]
    ]

    db_items = list(invoice.items.select_related("tax_adjustment_for__invoice").all())
    for idx, item in enumerate(db_items, start=1):
        meta_bits = []
        if cfg.get("show_sac_code", True) and item.sac_code:
            meta_bits.append(f"SAC {escape(item.sac_code)}")
        meta_bits.append(f"GST {item.gst_rate}%")
        if item.tax_adjustment_for_id:
            meta_bits.append(f"Original base Rs {_format_inr(item.tax_adjustment_base)}")
            meta_bits.append(f"Ref: {escape(item.tax_adjustment_for.invoice.invoice_number or '')}")
        else:
            meta_bits.append(f"Taxable ₹{_format_inr(item.taxable_value)}")
        if item.igst_amount:
            meta_bits.append(f"IGST ₹{_format_inr(item.igst_amount)}")
        else:
            meta_bits.append(f"CGST ₹{_format_inr(item.cgst_amount)}")
            meta_bits.append(f"SGST ₹{_format_inr(item.sgst_amount)}")
        desc_html = f"<b>{escape(item.description)}</b><br/><font size='6.8' color='#64748B'>{' • '.join(meta_bits)}</font>"
        qty_str = f"{Decimal(str(item.quantity)):.0f}" if Decimal(str(item.quantity)) % 1 == 0 else f"{item.quantity}"
        rows.append(
            [
                Paragraph(str(idx), style_body_c),
                Paragraph(desc_html, style_body),
                Paragraph(qty_str, style_body_c),
                Paragraph(f"₹{_format_inr(item.unit_price)}", style_body_r),
                Paragraph(f"<b>₹{_format_inr(item.line_total)}</b>", style_body_r),
            ]
        )

    # Pad blank rows so short invoices preserve the clean balanced A4 grid
    filler_count = max(0, 7 - len(db_items))
    for _ in range(filler_count):
        rows.append(["", "", "", "", ""])

    items_tbl = Table(rows, colWidths=col_widths, repeatRows=1, rowHeights=[8 * mm] + [None] * len(db_items) + [7 * mm] * filler_count)
    items_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _SLATE),
                ("GRID", (0, 0), (-1, -1), 0.7, _BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
                ("TOPPADDING", (0, 1), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 4.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(items_tbl)

    # 4. Lower Split (attached cleanly beneath table: Left Payment Info, Right Sub Total/Tax/TOTAL)
    left_info_parts = []
    if cfg.get("show_bank_details", True) and (
        (cfg.get("bank_account_number") or "").strip()
        or (cfg.get("bank_name") or "").strip()
        or (cfg.get("bank_ifsc") or "").strip()
    ):
        left_info_parts.append(f"<font size='{9.5 + size_delta}'><b>{'पेमेंट माहिती :' if is_mr else 'Payment Info:'}</b></font>")
        if cfg.get("bank_account_number"):
            left_info_parts.append(f"<b>Account #:</b> {escape(cfg['bank_account_number'])}")
        if cfg.get("bank_account_name"):
            left_info_parts.append(f"<b>A/C Name:</b> {escape(cfg['bank_account_name'])}")
        if cfg.get("bank_name"):
            left_info_parts.append(f"<b>Bank:</b> {escape(cfg['bank_name'])}")
        if cfg.get("bank_ifsc"):
            left_info_parts.append(f"<b>IFSC:</b> {escape(cfg['bank_ifsc'])}")
        left_info_parts.append("")

    if cfg.get("show_payment_summary", True):
        settled = invoice.advance_received + invoice.paid_amount
        left_info_parts.append(
            f"<b>{'आगाऊ / जमा :' if is_mr else 'Advance / Paid:'}</b> ₹{_format_inr(settled)} &nbsp;|&nbsp; "
            f"<b>{'बाकी रक्कम :' if is_mr else 'Balance Due:'}</b> ₹{_format_inr(invoice.balance_due)}"
        )
    if cfg.get("show_payment_details", True) and invoice.payment_mode_summary:
        left_info_parts.append(
            f"<b>{'पेमेंट प्रकार :' if is_mr else 'Mode:'}</b> {escape(invoice.payment_mode_summary)}"
        )
    if cfg.get("show_amount_in_words", True):
        mr_words = amount_to_marathi_words(invoice.grand_total or Decimal("0.00"))
        words_txt = mr_words if is_mr else (invoice.amount_in_words or "-")
        left_info_parts.append("")
        left_info_parts.append(f"<b>{'रक्कम अक्षरी :' if is_mr else 'Amount in Words:'}</b> <i>{escape(words_txt)}</i>")

    left_info_para = Paragraph("<br/>".join(left_info_parts), style_body)

    summary_rows = [
        [Paragraph(f"<b>{'करपात्र' if is_mr else 'Sub Total'}</b>", style_th_c), Paragraph(f"₹{_format_inr(invoice.taxable_amount)}", style_body_r)],
        [Paragraph("<b>CGST</b>", style_th_c), Paragraph(f"₹{_format_inr(invoice.cgst_amount)}", style_body_r)],
        [Paragraph("<b>SGST</b>", style_th_c), Paragraph(f"₹{_format_inr(invoice.sgst_amount)}", style_body_r)],
    ]
    if invoice.igst_amount and Decimal(str(invoice.igst_amount)) > 0:
        summary_rows.append(
            [Paragraph("<b>IGST</b>", style_th_c), Paragraph(f"₹{_format_inr(invoice.igst_amount)}", style_body_r)]
        )
    if invoice.round_off_amount and Decimal(str(invoice.round_off_amount)) != 0:
        summary_rows.append(
            [Paragraph(f"<b>{'पूर्णांक' if is_mr else 'Round Off'}</b>", style_th_c), Paragraph(f"₹{_format_inr(invoice.round_off_amount)}", style_body_r)]
        )
    total_idx = len(summary_rows)
    summary_rows.append(
        [
            Paragraph(f"<b>{'एकूण' if is_mr else 'TOTAL'}</b>", ParagraphStyle("GTL", parent=style_th_c, fontSize=base_fs + 0.8)),
            Paragraph(f"<b>₹{_format_inr(invoice.grand_total)}</b>", ParagraphStyle("GTV", parent=style_body_r, fontName=font_bold, fontSize=base_fs + 0.8, textColor=_SLATE_DARK)),
        ]
    )

    sum_tbl = Table(summary_rows, colWidths=[col_price, col_total])
    sum_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, total_idx - 1), _SLATE),
                ("BACKGROUND", (0, total_idx), (0, total_idx), _SLATE_DARK),
                ("GRID", (0, 0), (-1, -1), 0.7, _BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    right_sum_stack = [sum_tbl]
    if invoice.invoice_type == InvoiceType.TAX_INVOICE and all(it.is_tax_inclusive for it in db_items) and db_items:
        right_sum_stack.extend(
            [
                Spacer(1, 1.5 * mm),
                Paragraph(
                    "* सर्व किमती GST सह आहेत" if is_mr else "* Prices are inclusive of GST",
                    ParagraphStyle("InclNote", parent=style_muted, alignment=TA_RIGHT),
                ),
            ]
        )

    lower_tbl = Table(
        [[left_info_para, right_sum_stack]],
        colWidths=[col_no + col_desc + col_qty, col_price + col_total],
    )
    lower_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (0, 0), 10),
                ("RIGHTPADDING", (0, 0), (0, 0), 12),
                ("TOPPADDING", (1, 0), (1, 0), 0),
                ("LEFTPADDING", (1, 0), (1, 0), 0),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
            ]
        )
    )
    elements.append(lower_tbl)

    # 5. Optional Terms & Authorized Signatory
    if cfg.get("show_terms_and_conditions", False) and (invoice.terms_and_conditions or cfg.get("terms_and_conditions")):
        terms = invoice.terms_and_conditions or cfg.get("terms_and_conditions", "")
        elements.append(Spacer(1, 4 * mm))
        elements.append(Paragraph(f"<b>{'अटी व शर्ती:' if is_mr else 'Terms:'}</b> {escape(terms)}", style_muted))

    if cfg.get("show_authorized_signature", True):
        elements.append(Spacer(1, 8 * mm))
        sig_flow = [
            Paragraph(
                f"{escape(cfg.get('business_name_en', 'Eknath Agro Tourism'))} करिता"
                if is_mr
                else f"For <b>{escape(cfg.get('business_name_en', 'Eknath Agro Tourism'))}</b>",
                style_body_r,
            )
        ]
        sig_img = _load_image_flowable(cfg.get("signature_image_path"), 32, 13)
        if sig_img:
            sig_img.hAlign = "RIGHT"
            sig_flow.append(Spacer(1, 1.5 * mm))
            sig_flow.append(sig_img)
        else:
            sig_flow.append(Spacer(1, 8 * mm))
        sig_flow.append(
            Paragraph(
                f"<b>{escape(cfg.get('authorized_signatory_label', 'अधिकृत स्वाक्षरी / Authorised Signatory'))}</b>",
                style_body_r,
            )
        )
        sig_tbl = Table([["", sig_flow]], colWidths=[content_width * 0.52, content_width * 0.48])
        sig_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("PADDING", (0, 0), (-1, -1), 0)]))
        elements.append(sig_tbl)

    def _on_page(canvas, d):
        _draw_page_chrome(canvas, d, cfg, font_reg, font_bold)

    doc.build(elements, onFirstPage=_on_page, onLaterPages=_on_page)
    return buffer.getvalue()
