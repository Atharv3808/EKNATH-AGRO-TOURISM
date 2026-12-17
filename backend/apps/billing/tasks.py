from celery import shared_task
from .models import Invoice
from .pdf import generate_invoice_pdf_bytes


@shared_task(name="apps.billing.tasks.generate_invoice_pdf_task")
def generate_invoice_pdf_task(invoice_id: int) -> dict:
    invoice = Invoice.objects.select_related("customer", "booking").prefetch_related("items").get(pk=invoice_id)
    pdf_bytes = generate_invoice_pdf_bytes(invoice)
    return {"invoice_id": invoice_id, "size_bytes": len(pdf_bytes)}
