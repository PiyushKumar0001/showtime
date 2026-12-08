import secrets
from datetime import timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import Booking, Seat, SeatClaim, Show, Ticket


class BookingError(ValueError):
    pass


def upcoming():
    now = timezone.localtime()
    return Show.objects.select_related("movie", "screen__theater").filter(
        Q(date__gt=now.date()) | Q(date=now.date(), start_time__gt=now.time())
    ).order_by("date", "start_time", "screen_id")


def eligible_seats(show):
    return Seat.objects.filter(screen=show.screen, status="available").exclude(
        pk__in=SeatClaim.objects.filter(show=show).values("seat_id")
    )


def digest(booking, code):
    return salted_hmac("showtime.booking", f"{booking.booking_id}:{booking.email}:{code}",
                       algorithm="sha256").hexdigest()


def set_code(booking):
    code = f"{secrets.randbelow(1000000):06d}"
    booking.last_code_at = timezone.now()
    booking.expires_at = booking.last_code_at + timedelta(minutes=10)
    booking.otp_digest = digest(booking, code)
    booking.save()
    return code


def check_send_limit(user):
    recent = Booking.objects.filter(user=user, last_code_at__gt=timezone.now() - timedelta(minutes=1))
    if recent.exists():
        raise BookingError("A code was requested recently. Wait one minute before requesting another.")


@transaction.atomic
def begin(user, show_id, raw_ids):
    User.objects.select_for_update().get(pk=user.pk)
    show = upcoming().select_for_update().filter(pk=show_id).first()
    if not show:
        raise BookingError("This screening has already started.")
    if not 1 <= len(raw_ids) <= 8 or not all(v.isascii() and v.isdigit() and 0 < len(v) < 19 for v in raw_ids):
        raise BookingError("Choose between one and eight available seats.")
    seats = list(eligible_seats(show).filter(pk__in=raw_ids))
    if len(seats) != len(raw_ids):
        raise BookingError("Some of those seats are unavailable. Please choose again.")
    if not user.email:
        raise BookingError("Add your email address before requesting a code.")
    check_send_limit(user)
    Booking.objects.filter(user=user, status="pending").update(status="expired", otp_digest="")
    booking = Booking.objects.create(user=user, show=show, email=user.email,
                                     total_amount=show.price * len(seats))
    booking.seats.set(seats)
    return booking, set_code(booking)


@transaction.atomic
def resend_code(user, booking_id):
    User.objects.select_for_update().get(pk=user.pk)
    booking = Booking.objects.select_for_update().get(user=user, booking_id=booking_id)
    if booking.status != "pending" or not upcoming().filter(pk=booking.show_id).exists():
        raise BookingError("Choose seats again to start a new booking.")
    check_send_limit(user)
    return booking, set_code(booking)


@transaction.atomic
def verify(user, booking_id, code):
    User.objects.select_for_update().get(pk=user.pk)
    booking = Booking.objects.select_for_update().get(user=user, booking_id=booking_id)
    if booking.status == "confirmed":
        return booking, "", False
    if booking.status != "pending":
        return booking, "This request is closed. Please choose seats again.", False
    if not booking.expires_at or booking.expires_at <= timezone.now():
        return booking, "This code has expired. Request a fresh code below.", False
    if not constant_time_compare(booking.otp_digest, digest(booking, code)):
        booking.attempts += 1
        if booking.attempts >= 5:
            booking.status, booking.otp_digest = "expired", ""
        booking.save(update_fields=["attempts", "status", "otp_digest"])
        return booking, ("Too many attempts. Choose seats again." if booking.status == "expired"
                         else "That code didn’t match. Check your latest email and try again."), False
    show = upcoming().select_for_update().filter(pk=booking.show_id).first()
    ids = list(booking.seats.values_list("pk", flat=True))
    if not show or not ids or eligible_seats(show).filter(pk__in=ids).count() != len(ids):
        booking.status, booking.otp_digest = "expired", ""
        booking.save(update_fields=["status", "otp_digest"])
        return booking, "This screening or seat selection is no longer available. Please choose again.", False
    # Only a confirmed ticket takes a seat off this screening's map.
    SeatClaim.objects.bulk_create([SeatClaim(show=show, seat_id=i, booking=booking) for i in ids])
    Ticket.objects.bulk_create([Ticket(booking=booking, seat_id=i) for i in ids])
    booking.status, booking.otp_digest = "confirmed", ""
    booking.save(update_fields=["status", "otp_digest"])
    return booking, "", True


@transaction.atomic
def cancel(user, booking_id):
    booking = Booking.objects.select_for_update().get(user=user, booking_id=booking_id)
    if booking.status != "confirmed" or not upcoming().filter(pk=booking.show_id).exists():
        raise BookingError("Only an upcoming confirmed booking can be cancelled.")
    if booking.tickets.filter(checked_in_at__isnull=False).exists():
        raise BookingError("This booking has already been used for admission.")
    booking.claims.all().delete()
    booking.status = "cancelled"
    booking.save(update_fields=["status"])
