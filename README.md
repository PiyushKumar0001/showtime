# Showtime

A cinema booking app built with Django. Pick a screening, choose seats on a live availability map, and confirm the booking with a code sent to your email. Each confirmed seat gets a ticket in a downloadable PDF.

![Showtime movie catalogue](docs/movies.webp)

## Booking experience

- **Accounts** — Sign up with a username, email, and password. Sign-in returns you to the film or screening you originally opened.
- **Programme** — Search current films by title or language, filter by genre, or browse screenings by cinema. Showtimes use India Standard Time.
- **Seats** — Choose up to eight seats. The server calculates the ticket value and checks availability again on confirmation. The first valid confirmation gets the seats.
- **Email verification** — A six-digit code expires after ten minutes. New requests have a one-minute cooldown. Five incorrect entries close the request.
- **Tickets** — A successful verification emails a PDF with one page per seat. My bookings supports downloads, email retries, and cancellation before showtime. The project records ticket value and does not collect payments.
- **Staff** — Django admin manages films, posters, cinemas, screens, seats, and schedules. Staff can inspect bookings and tickets.

| Login | Seat selection |
|---|---|
| ![Showtime login](docs/login.webp) | ![Screen seat map and booking summary](docs/seats.webp) |

## Quick start

Open a terminal beside `manage.py`. The commands below use Python 3.12. On Windows, `setup.bat` also detects Python 3.13 and 3.14.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_showtime
python manage.py runserver
```

Open [localhost:8000](http://127.0.0.1:8000), create an account, and select a screening. The sample programme includes four fictional films, three cinemas, and a rolling seven-day schedule. Run the seed command again to add future dates. Local email preview works immediately. In a second activated terminal, run `python manage.py preview_mail` to read the latest code.

**Windows, PyCharm, Gmail SMTP, production hosting, original-project upgrades, and SQLite-to-MySQL transfers** are covered in [LOCAL_SETUP.md](LOCAL_SETUP.md).

## Project layout

| Path | Responsibility |
|---|---|
| `bookmyshow/` | Django settings, URL routing, WSGI and ASGI entry points inherited from the original project |
| `tickets/models.py`, `tickets/migrations/` | Catalogue, screenings, bookings, tickets, and per-screening seat allocation |
| `tickets/booking.py` | OTP lifecycle, seat validation, transaction boundaries, and cancellation |
| `tickets/delivery.py` | Multipart email, delivery retry, and PDF generation |
| `tickets/templates/`, `tickets/static/` | Customer pages, branded email templates, cinema artwork, and local fonts |
| `tickets/management/commands/` | Sample programme, local mail preview, and verified database transfer |
| `deploy/` | Gunicorn systemd service and Nginx site configuration |

## Development

```bash
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

SQLite is the default database. MySQL uses Django’s native MySQL backend with the optional `mysqlclient` driver. Ticket attachments are generated from confirmed booking records. No customer accounts, mailbox credentials, or production data ship with the source.
