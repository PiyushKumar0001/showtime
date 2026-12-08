from django.db import migrations


def rebuild_claims(apps, schema_editor):
    Booking = apps.get_model("tickets", "Booking")
    Claim = apps.get_model("tickets", "SeatClaim")
    Seat = apps.get_model("tickets", "Seat")
    db = schema_editor.connection.alias
    for booking in Booking.objects.using(db).select_related("user").iterator():
        seats = list(booking.seats.using(db).values_list("pk", flat=True))
        Booking.objects.using(db).filter(pk=booking.pk).update(email=booking.user.email)
        if booking.status == "confirmed":
            for seat in seats:
                _, created = Claim.objects.using(db).get_or_create(
                    show_id=booking.show_id, seat_id=seat, defaults={"booking_id": booking.pk}
                )
                if not created:
                    raise ValueError(f"Duplicate confirmed seat in show {booking.show_id}. Review booking {booking.pk}.")
        Seat.objects.using(db).filter(pk__in=seats, status="booked").update(status="available")


class Migration(migrations.Migration):
    dependencies = [("tickets", "0002_booking_verification")]
    operations = [migrations.RunPython(rebuild_claims, migrations.RunPython.noop)]
