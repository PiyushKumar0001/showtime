from datetime import datetime, time, timedelta
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Permission, User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from . import booking as flow
from .models import Booking, Seat, Show, Ticket


class GateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_showtime", stdout=StringIO())
        cls.staff = User.objects.create_user("usher", is_staff=True)
        cls.staff.user_permissions.add(Permission.objects.get(codename="admit_ticket"))
        cls.owner = User.objects.create_user("guest")
        cls.show = Show.objects.select_related("screen").first()
        cls.show.date = timezone.localdate()
        cls.show.start_time, cls.show.end_time = time(14), time(16)
        cls.show.save()
        cls.booking = Booking.objects.create(user=cls.owner, show=cls.show, total_amount=400, status="confirmed")
        seats = list(Seat.objects.filter(screen=cls.show.screen).order_by("pk")[:2])
        cls.booking.seats.set(seats)
        cls.first, cls.second = [Ticket.objects.create(booking=cls.booking, seat=seat) for seat in seats]

    def setUp(self):
        self.url = reverse("gate_check_in", args=[self.first.ticket_id])
        self.client.force_login(self.staff)
        self.noon = timezone.make_aware(datetime.combine(self.show.date, time(12)))
        clock = patch("tickets.gate.timezone.now", return_value=self.noon)
        clock.start()
        self.addCleanup(clock.stop)

    def test_scan_then_admit_once_per_seat(self):
        response = self.client.get(self.url)
        self.assertContains(response, "Ready for entry")
        self.assertContains(response, self.show.screen.theater.name)
        self.first.refresh_from_db()
        self.assertIsNone(self.first.checked_in_at)
        self.assertContains(self.client.post(self.url), "Entry confirmed")
        self.first.refresh_from_db()
        self.assertEqual(self.first.checked_in_by, self.staff)
        timestamp = self.first.checked_in_at
        self.assertContains(self.client.get(self.url), "Already checked in")
        self.assertContains(self.client.post(self.url), "Already checked in")
        self.first.refresh_from_db()
        self.assertEqual(self.first.checked_in_at, timestamp)
        self.assertIsNone(Ticket.objects.get(pk=self.second.pk).checked_in_at)
        self.assertContains(self.client.post(reverse("gate_check_in", args=[self.second.ticket_id])), "Entry confirmed")

    def test_permissions_and_csrf(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        for user in [self.owner, User.objects.create_user("staffviewer", is_staff=True)]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.post(self.url).status_code, 403)
        self.owner.user_permissions.add(Permission.objects.get(codename="admit_ticket"))
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.url).status_code, 403)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(client.post(self.url).status_code, 403)
        self.assertIsNone(Ticket.objects.get(pk=self.first.pk).checked_in_at)

    def test_cancelled_unknown_and_wrong_time(self):
        self.assertEqual(self.client.get(reverse("gate_check_in", args=[uuid4()])).status_code, 404)
        with patch("tickets.gate.timezone.now", return_value=self.noon - timedelta(days=1)):
            self.assertContains(self.client.post(self.url), "Different show date")
        with patch("tickets.gate.timezone.now", return_value=self.noon + timedelta(hours=4)):
            self.assertContains(self.client.post(self.url), "Screening ended")
        flow.cancel(self.owner, self.booking.booking_id)
        self.assertContains(self.client.post(self.url), "Booking inactive")
        self.assertIsNone(Ticket.objects.get(pk=self.first.pk).checked_in_at)

    def test_midnight_screening_and_cancellation_after_entry(self):
        self.show.start_time, self.show.end_time = time(23), time(1)
        self.show.save()
        with patch("tickets.gate.timezone.now", return_value=self.noon + timedelta(hours=12, minutes=30)):
            self.assertContains(self.client.post(self.url), "Entry confirmed")
        with self.assertRaisesMessage(flow.BookingError, "already been used"):
            flow.cancel(self.owner, self.booking.booking_id)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, "confirmed")
