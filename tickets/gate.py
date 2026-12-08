from datetime import datetime, timedelta

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Booking, Ticket


def admission_state(ticket, now):
    if ticket.booking.status != "confirmed":
        return "invalid"
    if ticket.checked_in_at:
        return "used"
    show = ticket.booking.show
    local_now = timezone.localtime(now)
    if local_now.date() < show.date:
        return "early"
    end_date = show.date + timedelta(days=show.end_time <= show.start_time)
    end = timezone.make_aware(datetime.combine(end_date, show.end_time))
    return "ended" if now >= end else "ready"


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def check_in(request, ticket_id):
    if not request.user.is_staff or not request.user.has_perm("tickets.admit_ticket"):
        raise PermissionDenied
    tickets = Ticket.objects.select_related("seat", "booking__show__movie", "booking__show__screen__theater")
    if request.method == "POST":
        with transaction.atomic():
            # Cancellations and admissions both take the booking lock first.
            booking = get_object_or_404(Booking.objects.select_for_update(),
                                        pk=Ticket.objects.filter(ticket_id=ticket_id).values("booking_id")[:1])
            ticket = get_object_or_404(tickets, ticket_id=ticket_id, booking=booking)
            now = timezone.now()
            state = admission_state(ticket, now)
            if state == "ready":
                ticket.checked_in_at = now
                ticket.checked_in_by = request.user
                ticket.save(update_fields=["checked_in_at", "checked_in_by"])
                state = "admitted"
    else:
        ticket = get_object_or_404(tickets, ticket_id=ticket_id)
        state = admission_state(ticket, timezone.now())
    return render(request, "tickets/gate_check_in.html", {
        "ticket": ticket, "show": ticket.booking.show, "state": state,
    })
