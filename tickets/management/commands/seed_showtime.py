from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from tickets.models import Movie, Theater, Screen, Show, Seat


FILMS = [
    ("The Night Line", "nightline", "Thriller", "Hindi", 118,
     "On the last train through the Western Ghats, a railway photographer finds a passenger in every frame who never boarded."),
    ("Pink City Summer", "pinkcity", "Romance", "Hindi", 106,
     "A sign painter and a travelling musician spend one hot Jaipur afternoon chasing the song that brought them home."),
    ("Above the Snowline", "summit", "Adventure", "English", 112,
     "When a storm cuts off a Himalayan survey camp, a young mountain guide retraces her father’s final route."),
    ("After the Rain", "afterhours", "Drama", "Bengali", 104,
     "One Kolkata monsoon night brings a taxi driver and an overnight radio host together after years of silence."),
]
VENUES = [
    ("Marigold Picturehouse", "Jaipur", "18 Pink Square Road", "302001"),
    ("Orbit Cinema", "Gurugram", "42 Central Avenue, Sector 29", "122001"),
    ("The Lantern", "New Delhi", "7 Lodhi Lane", "110003"),
]


class Command(BaseCommand):
    help = "Add the sample programme and schedule the next seven days."

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        films = []
        for title, art, genre, lang, minutes, description in FILMS:
            movie, _ = Movie.objects.get_or_create(title=title, artwork=art, defaults={
                "genre": genre, "language": lang, "duration": minutes,
                "description": description, "release_date": date(2026, 1, 1)})
            films.append(movie)
        made = 0
        for v, (name, city, addr, pin) in enumerate(VENUES):
            venue, _ = Theater.objects.get_or_create(name=name, city=city, defaults={"address": addr, "pincode": pin})
            screen, _ = Screen.objects.get_or_create(theater=venue, name="Screen 01", defaults={"capacity": 48})
            for row in "ABCDEF":
                for num in range(1, 9):
                    Seat.objects.get_or_create(screen=screen, row=row, number=num)
            for day in range(7):
                date_ = today + timedelta(days=day)
                for j, hour in enumerate((10, 13, 16, 19)):
                    film = films[(j + v + date_.toordinal()) % len(films)]
                    start = time(hour, 30)
                    _, created = Show.objects.get_or_create(screen=screen, date=date_, start_time=start, defaults={
                        "movie": film, "end_time": (datetime.combine(date_, start) + timedelta(minutes=film.duration)).time(),
                        "price": Decimal(180 + v*30 + j*20)})
                    made += created
        self.stdout.write(self.style.SUCCESS(f"Programme ready. Added {made} screenings."))
