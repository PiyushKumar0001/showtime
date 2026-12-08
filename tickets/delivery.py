import logging
import os
import smtplib
from datetime import timedelta
from io import BytesIO

from django.core.mail import EmailMultiAlternatives
from django.db.models import Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .models import Booking

log = logging.getLogger(__name__)


def fit_line(text, font, size, width):
    if stringWidth(text, font, size) <= width:
        return text
    while text and stringWidth(text + "…", font, size) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def draw_entry_code(pdf, url):
    x, y, side = 323, 103, 112
    pdf.setFillColor(HexColor("#ffffff"))
    pdf.rect(x, y, side, side, fill=1, stroke=0)
    qr = QrCodeWidget(url, barWidth=side, barHeight=side, barBorder=4, barLevel="M")
    drawing = Drawing(side, side)
    drawing.add(qr)
    renderPDF.draw(drawing, pdf, x, y)
    pdf.linkURL(url, (x, y, x + side, y + side), relative=0, thickness=0)
    pdf.setFillColor(HexColor("#cbb3e8"))
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawCentredString(x + side / 2, 89, "SCAN AT ENTRY")


def ticket_pdf(booking, tickets=None, *, origin=None):
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=(460, 320))
    origin = (os.getenv("SHOWTIME_PUBLIC_URL") or origin or "http://127.0.0.1:8000").rstrip("/")
    pdf.setAuthor("Piyush Soni")
    pdf.setTitle(f"Showtime | {booking.show.movie.title}")
    show = booking.show
    for ticket in tickets if tickets is not None else booking.tickets.select_related("seat").order_by("seat__row", "seat__number"):
        pdf.setFillColor(HexColor("#191820"))
        pdf.rect(0, 0, 460, 320, stroke=0, fill=1)
        pdf.setFillColor(HexColor("#d4ff3f"))
        pdf.setFont("Helvetica-BoldOblique", 22)
        pdf.drawString(24, 283, "SHOWTIME")
        pdf.setFont("Helvetica", 10)
        pdf.drawRightString(434, 286, "ADMIT ONE")
        pdf.setFillColor(HexColor("#cbb3e8"))
        title = show.movie.title
        pdf.setFont("Helvetica-Bold", 20)
        for n, line in enumerate(simpleSplit(title, "Helvetica-Bold", 20, 410)[:2]):
            pdf.drawString(24, 248 - n*23, fit_line(line, "Helvetica-Bold", 20, 410))
        pdf.setFillColor(HexColor("#ffffff"))
        pdf.setFont("Helvetica", 12)
        pdf.drawString(24, 183, fit_line(show.screen.theater.name, "Helvetica", 12, 286))
        pdf.drawString(24, 161, fit_line(f"{show.screen.name}  /  {show.screen.theater.city}", "Helvetica", 12, 286))
        pdf.drawString(24, 139, f"{show.date:%d %b %Y}   {show.start_time:%I:%M %p} IST")
        pdf.setFillColor(HexColor("#d4ff3f"))
        pdf.setFont("Helvetica-Bold", 23)
        pdf.drawString(24, 98, f"SEAT  {ticket.seat.row}{ticket.seat.number}")
        path = reverse("gate_check_in", args=[ticket.ticket_id])
        draw_entry_code(pdf, origin + path)
        pdf.setStrokeColor(HexColor("#cbb3e8"))
        pdf.setDash(2, 3)
        pdf.line(24, 76, 436, 76)
        pdf.setFont("Helvetica", 9)
        pdf.setFillColor(HexColor("#ffffff"))
        pdf.drawString(24, 50, f"Booking   {booking.booking_id}")
        pdf.drawString(24, 32, f"Ticket       {ticket.ticket_id}")
        pdf.setFillColor(HexColor("#cbb3e8"))
        pdf.setFont("Helvetica-Oblique", 8)
        pdf.drawRightString(435, 32, "Created by Piyush Soni")
        pdf.showPage()
    pdf.save()
    return output.getvalue()


def send(kind, booking, code="", *, origin=None):
    subject = "Your Showtime booking code" if kind == "code" else f"Your Showtime tickets | {booking.show.movie.title}"
    context = {"booking": booking, "show": booking.show, "code": code,
               "seats": ", ".join(f"{s.row}{s.number}" for s in booking.seats.order_by("row", "number"))}
    message = EmailMultiAlternatives(subject, render_to_string(f"email/{kind}.txt", context),
                                     to=[booking.email or booking.user.email])
    message.attach_alternative(render_to_string(f"email/{kind}.html", context), "text/html")
    if kind == "ticket":
        message.attach(f"Showtime-{booking.booking_id}.pdf", ticket_pdf(booking, origin=origin), "application/pdf")
    try:
        return bool(message.send())
    except (OSError, smtplib.SMTPException):
        log.warning("Email delivery failed for booking %s", booking.booking_id)
        return False


def deliver_ticket(booking, *, origin=None):
    now = timezone.now()
    ready = Booking.objects.filter(pk=booking.pk, status="confirmed").filter(
        Q(delivery_attempt_at__isnull=True) | Q(delivery_attempt_at__lte=now - timedelta(minutes=1))
    )
    if not ready.update(delivery_attempt_at=now):
        return "Please wait a minute before requesting another ticket email."
    if send("ticket", booking, origin=origin):
        Booking.objects.filter(pk=booking.pk).update(ticket_emailed_at=now)
        return ""
    return "Your booking is confirmed. Email delivery failed. Download your ticket here or retry in a minute."
