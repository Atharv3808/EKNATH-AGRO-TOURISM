from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.core.models import BusinessProfile
from .models import Payment


def generate_payment_receipt_pdf_bytes(payment: Payment) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A5, rightMargin=10 * mm, leftMargin=10 * mm, topMargin=10 * mm, bottomMargin=10 * mm)
    styles = getSampleStyleSheet()
    normal = styles["Normal"]
    normal.fontSize = 9

    profile = BusinessProfile.objects.filter(is_active=True).first()
    biz_name = profile.business_name if profile else "Eknath Agro Tourism"
    biz_gstin = profile.gstin if profile else "27ADGFS3125H1Z4"

    elements = [
        Paragraph(f"<b><font size='12' color='#1B4332'>{biz_name}</font></b><br/>GSTIN: {biz_gstin}", normal),
        Spacer(1, 3 * mm),
        Paragraph("<b><font size='11'>PAYMENT RECEIPT</font></b>", normal),
        Spacer(1, 3 * mm),
    ]

    data = [
        ["Receipt No:", payment.payment_reference],
        ["Date:", payment.payment_date.strftime("%d-%m-%Y %H:%M")],
        ["Customer:", f"{payment.customer.name} ({payment.customer.mobile})"],
        ["Payment Type:", payment.payment_type],
        ["Payment Mode:", payment.payment_method],
        ["Transaction ID:", payment.transaction_id or "-"],
        ["Amount:", f"Rs. {payment.amount}"],
        ["Notes:", payment.notes or "-"],
    ]
    tbl = Table(data, colWidths=[38 * mm, 85 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    return buffer.getvalue()
