from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import booking as flow
from .models import Booking, Movie, Seat, SeatClaim, Show, Ticket


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ShowtimeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_showtime", stdout=StringIO())
        cls.user = User.objects.create_user("tester", "first@example.invalid", "Test-window-197")
        cls.other = User.objects.create_user("second", "second@example.invalid", "Test-window-266")
        cls.show = flow.upcoming().last()
        cls.seat = cls.show.screen.seats.first()

    def setUp(self):
        self.client.force_login(self.user)

    def start(self, user=None):
        return flow.begin(user or self.user, self.show.pk, [str(self.seat.pk)])

    def test_private_routes_and_signup_return_to_film(self):
        self.client.logout()
        film = reverse("movie_detail", args=[self.show.movie_id])
        for page in ["/", film, "/cinemas/", "/my-bookings/"]:
            self.assertRedirects(self.client.get(page), f"/accounts/login/?next={page}")
        result = self.client.post(reverse("signup"), {"username":"cinemafan", "email":"fan@example.invalid",
            "password1":"First-night-456", "password2":"First-night-456", "next":film})
        self.assertRedirects(result, film)
        self.assertContains(self.client.get(film), self.show.movie.title)

    def test_external_next_falls_back_to_home(self):
        self.client.logout()
        result = self.client.post(reverse("signup"), {"username":"newfan", "email":"fan@example.invalid",
            "password1":"First-night-456", "password2":"First-night-456", "next":"https://example.invalid/"})
        self.assertRedirects(result, "/")

    def test_login_validation_and_reset(self):
        self.client.logout()
        self.assertContains(self.client.post(reverse("login"), {"username":"tester", "password":"incorrect"}),
                            "correct username", status_code=200)
        self.client.post(reverse("password_reset"), {"email":self.user.email})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(self.user.username, mail.outbox[0].body)
        self.assertRedirects(self.client.post(reverse("login"),
                             {"username":"tester", "password":"Test-window-197"}), "/")

    def test_booking_email_and_pdf_end_to_end(self):
        path = reverse("select_seats", args=[self.show.pk])
        ids = list(self.show.screen.seats.order_by("pk").values_list("pk", flat=True)[:2])
        self.client.post(path, {"seats":ids})
        booking = Booking.objects.get()
        self.assertEqual(booking.status, "pending")
        self.assertEqual(booking.total_amount, self.show.price * 2)
        self.assertEqual(Ticket.objects.count(), 0)
        otp = mail.outbox[0].body.splitlines()[0].split()[-1]
        self.assertEqual(len(otp), 6)
        self.assertNotEqual(booking.otp_digest, otp)
        verify = reverse("verify_booking", args=[booking.booking_id])
        self.client.post(verify, {"code":otp})
        self.client.post(verify, {"code":otp})
        booking.refresh_from_db()
        self.assertEqual(booking.status, "confirmed")
        self.assertFalse(booking.otp_digest)
        self.assertEqual((Ticket.objects.count(), SeatClaim.objects.count(), len(mail.outbox)), (2, 2, 2))
        email = mail.outbox[-1]
        self.assertEqual(email.to, [self.user.email])
        self.assertIn("#cbb3e8", email.alternatives[0].content)
        self.assertTrue(email.attachments[0].content.startswith(b"%PDF"))
        pdf = self.client.get(reverse("booking_pdf", args=[booking.booking_id]))
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertContains(pdf, b"/Count 2")

    def test_private_tickets_and_cancellation(self):
        b, code = self.start()
        flow.verify(self.user, b.booking_id, code)
        pdf = reverse("generate_ticket_pdf", args=[b.tickets.get().ticket_id])
        cancel = reverse("cancel_booking", args=[b.booking_id])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(pdf).status_code, 404)
        self.assertEqual(self.client.post(cancel).status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(cancel).status_code, 405)
        self.client.post(cancel)
        self.assertTrue(flow.eligible_seats(self.show).filter(pk=self.seat.pk).exists())
        self.assertEqual(self.client.get(pdf).status_code, 404)

    def test_competing_bookings_have_one_winner(self):
        a, ac = self.start()
        b, bc = self.start(self.other)
        self.assertTrue(flow.verify(self.user, a.booking_id, ac)[2])
        result, error, issued = flow.verify(self.other, b.booking_id, bc)
        self.assertTrue(error)
        self.assertFalse(issued)
        self.assertEqual(result.status, "expired")
        self.assertEqual(Ticket.objects.count(), 1)
        another_show = Show.objects.filter(screen=self.show.screen).exclude(pk=self.show.pk).first()
        self.assertTrue(flow.eligible_seats(another_show).filter(pk=self.seat.pk).exists())

    def test_expiry_resend_and_attempt_limit(self):
        b, code = self.start()
        with self.assertRaises(flow.BookingError):
            flow.resend_code(self.user, b.booking_id)
        yesterday = timezone.now() - timedelta(days=1)
        Booking.objects.filter(pk=b.pk).update(expires_at=yesterday, last_code_at=yesterday)
        self.assertIn("expired", flow.verify(self.user, b.booking_id, code)[1])
        with patch("tickets.booking.secrets.randbelow", return_value=123456):
            flow.resend_code(self.user, b.booking_id)
        for _ in range(5):
            self.assertFalse(flow.verify(self.user, b.booking_id, "000000")[2])
        with self.assertRaises(flow.BookingError):
            flow.resend_code(self.user, b.booking_id)
        self.assertFalse(flow.verify(self.user, b.booking_id, "123456")[2])
        self.assertFalse(Ticket.objects.exists())

    def test_invalid_seats_rejected(self):
        wrong = Seat.objects.exclude(screen=self.show.screen).first()
        for selection in [[], [str(wrong.pk)], ["a"], [str(self.seat.pk)]*2]:
            with self.assertRaises(flow.BookingError):
                flow.begin(self.user, self.show.pk, selection)
        self.assertFalse(Booking.objects.exists())

    def test_email_failure_keeps_ticket_and_allows_retry(self):
        b, code = self.start()
        with patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("offline")):
            result = self.client.post(reverse("verify_booking", args=[b.booking_id]), {"code":code}, follow=True)
        self.assertContains(result, "Email delivery failed")
        self.assertContains(result, "Download tickets")
        Booking.objects.filter(pk=b.pk).update(delivery_attempt_at=timezone.now()-timedelta(minutes=2))
        self.client.post(reverse("email_ticket", args=[b.booking_id]))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(Ticket.objects.count(), 1)

    def test_catalogue_search_and_repeat_seed(self):
        count = Show.objects.count()
        call_command("seed_showtime", stdout=StringIO())
        self.assertEqual(Show.objects.count(), count)
        self.assertEqual(Movie.objects.count(), 4)
        self.assertContains(self.client.get("/", {"q":"Bengali"}), "After the Rain")
        self.assertNotContains(self.client.get("/", {"q":"absent"}), 'class="film"')

    def test_staff_navigation_and_admin(self):
        self.assertNotContains(self.client.get("/"), "Admin panel")
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.user.is_staff = self.user.is_superuser = True
        self.user.save()
        self.assertContains(self.client.get("/"), "Admin panel")
        self.assertContains(self.client.get("/admin/"), "Cinema operations")
        self.assertContains(self.client.get("/admin/tickets/movie/"), "Pink City Summer")
