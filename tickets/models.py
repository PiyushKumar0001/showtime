import uuid

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.templatetags.static import static


class Movie(models.Model):
    artwork = models.CharField(max_length=32, blank=True, choices=[(k, k.title()) for k in ("nightline", "pinkcity", "summit", "afterhours")])
    title = models.CharField(max_length=200)
    description = models.TextField()
    duration = models.IntegerField(help_text="Duration in minutes")
    release_date = models.DateField()
    poster = models.ImageField(upload_to='movie_posters/', null=True, blank=True)
    genre = models.CharField(max_length=100)
    language = models.CharField(max_length=50)

    @property
    def art_url(self):
        if self.poster:
            return self.poster.url
        return static(f"showtime/art/{self.artwork or 'fallback'}.webp")

    def __str__(self):
        return self.title

class Theater(models.Model):
    name = models.CharField(max_length=200)
    address = models.TextField()
    city = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10)

    def __str__(self):
        return self.name

class Screen(models.Model):
    theater = models.ForeignKey(Theater, on_delete=models.CASCADE, related_name='screens')
    name = models.CharField(max_length=50)
    capacity = models.IntegerField()

    def __str__(self):
        return f"{self.theater.name} - {self.name}"

class Show(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='shows')
    screen = models.ForeignKey(Screen, on_delete=models.CASCADE, related_name='shows')
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    price = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return f"{self.movie.title} at {self.screen.theater.name} - {self.screen.name} ({self.date} {self.start_time})"

class Seat(models.Model):
    SEAT_STATUS_CHOICES = [
        ('available', 'Available'),
        ('booked', 'Booked'),
        ('reserved', 'Reserved'),
    ]

    ROW_CHOICES = [
        ('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D'), ('E', 'E'),
        ('F', 'F'), ('G', 'G'), ('H', 'H'), ('I', 'I'), ('J', 'J'),
    ]

    screen = models.ForeignKey(Screen, on_delete=models.CASCADE, related_name='seats')
    row = models.CharField(max_length=1, choices=ROW_CHOICES)
    number = models.IntegerField()
    status = models.CharField(max_length=10, choices=SEAT_STATUS_CHOICES, default='available')

    class Meta:
        unique_together = ('screen', 'row', 'number')

    def __str__(self):
        return f"{self.screen.name} - {self.row}{self.number}"

class Booking(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('expired', 'Expired'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
    ]

    email = models.EmailField(blank=True)
    otp_digest = models.CharField(max_length=128, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    last_code_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    ticket_emailed_at = models.DateTimeField(null=True, blank=True)
    delivery_attempt_at = models.DateTimeField(null=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings')
    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name='bookings')
    seats = models.ManyToManyField(Seat, related_name='bookings')
    booking_date = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    booking_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)

    def __str__(self):
        return f"Booking {self.booking_id} by {self.user.username}"

class Ticket(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='tickets')
    seat = models.ForeignKey(Seat, on_delete=models.CASCADE, related_name='tickets')
    ticket_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)

    checked_in_at = models.DateTimeField(null=True, blank=True, editable=False)
    checked_in_by = models.ForeignKey(
        User, null=True, blank=True, editable=False, on_delete=models.SET_NULL,
        related_name="admitted_tickets",
    )

    class Meta:
        permissions = [("admit_ticket", "Can admit ticket holders at the theatre")]

    def __str__(self):
        return f"Ticket {self.ticket_id} for {self.booking.show.movie.title}"


class SeatClaim(models.Model):
    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name="claims")
    seat = models.ForeignKey(Seat, on_delete=models.CASCADE)
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="claims")

    class Meta:
        constraints = [models.UniqueConstraint(fields=("show", "seat"), name="one_seat_per_show")]
