from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import booking as flow
from .delivery import deliver_ticket, send, ticket_pdf
from .forms import EmailForm, SignupForm
from .models import Booking, Movie, Theater, Ticket


def safe_next(request):
    target = request.POST.get("next") or request.GET.get("next", "")
    if url_has_allowed_host_and_scheme(target, {request.get_host()}, require_https=request.is_secure()):
        return target
    return reverse("home")


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect(safe_next(request))
    return render(request, "registration/signup.html", {"form": form, "next": safe_next(request)})


@login_required
def account_email(request):
    form = EmailForm(request.POST if request.method == "POST" else None, initial={"email": request.user.email})
    if request.method == "POST" and form.is_valid():
        request.user.email = form.cleaned_data["email"]
        request.user.save(update_fields=["email"])
        messages.success(request, "Ticket email updated.")
        return redirect(safe_next(request))
    return render(request, "registration/account_email.html", {"form": form, "next": safe_next(request)})


@login_required
def home(request):
    films = Movie.objects.filter(shows__in=flow.upcoming()).distinct().order_by("pk")
    query = request.GET.get("q", "").strip()
    genre = request.GET.get("genre", "")
    genres = list(films.order_by("genre").values_list("genre", flat=True).distinct())
    feature = films.filter(artwork="nightline").first() or films.first()
    if query:
        films = films.filter(Q(title__icontains=query) | Q(language__icontains=query))
    if genre:
        films = films.filter(genre=genre)
    return render(request, "tickets/home.html", {"movies": films, "feature": feature,
                  "genres": genres, "genre": genre, "q": query, "section": "home"})


@login_required
def cinemas(request):
    theaters = Theater.objects.order_by("city", "name")
    return render(request, "tickets/cinemas.html", {"theaters": theaters, "section": "cinemas"})


@login_required
def cinema(request, theater_id):
    theater = get_object_or_404(Theater, pk=theater_id)
    return render(request, "tickets/cinema.html", {"theater": theater, "section": "cinemas",
                  "shows": flow.upcoming().filter(screen__theater=theater)})


@login_required
def movie_detail(request, movie_id, theater_id=None):
    movie = get_object_or_404(Movie, pk=movie_id)
    shows = flow.upcoming().filter(movie=movie)
    theater = get_object_or_404(Theater, pk=theater_id) if theater_id else None
    if theater:
        shows = shows.filter(screen__theater=theater)
    return render(request, "tickets/movie_detail.html", {"movie": movie, "shows": shows,
                  "theater": theater, "section": "home"})


@login_required
def select_seats(request, show_id):
    show = get_object_or_404(flow.upcoming(), pk=show_id)
    if request.method == "POST":
        if not request.user.email:
            return redirect(reverse("account_email") + "?next=" + request.path)
        try:
            booking, code = flow.begin(request.user, show_id, request.POST.getlist("seats"))
        except flow.BookingError as exc:
            messages.error(request, str(exc))
        else:
            if not send("code", booking, code):
                messages.error(request, "Email delivery failed. Request another code in a minute.")
            return redirect("verify_booking", booking.booking_id)
    seats = show.screen.seats.order_by("row", "number")
    available = set(flow.eligible_seats(show).values_list("pk", flat=True))
    return render(request, "tickets/select_seats.html", {"show": show, "seats": seats,
                  "available": available, "section": "home"})


def owned(request, booking_id):
    return get_object_or_404(Booking.objects.select_related("show__movie", "show__screen__theater"),
                             booking_id=booking_id, user=request.user)


@login_required
def booking_confirmation(request):
    booking = request.user.bookings.filter(status="pending").order_by("-pk").first()
    return redirect("verify_booking", booking.booking_id) if booking else redirect("user_bookings")


@login_required
def verify_booking(request, booking_id):
    booking = owned(request, booking_id)
    if booking.status != "pending":
        return redirect("booking_detail", booking_id)
    if request.method == "POST":
        booking, error, issued = flow.verify(request.user, booking_id, request.POST.get("code", "").strip()[:32])
        if error:
            messages.error(request, error)
            if booking.status != "pending":
                return redirect("booking_detail", booking_id)
        else:
            if issued:
                warning = deliver_ticket(booking, origin=request.build_absolute_uri("/"))
                if warning:
                    messages.warning(request, warning)
            return redirect("booking_detail", booking_id)
    return render(request, "tickets/booking_confirmation.html", {"booking": booking, "section": "bookings"})


@login_required
@require_POST
def resend(request, booking_id):
    owned(request, booking_id)
    try:
        booking, code = flow.resend_code(request.user, booking_id)
    except flow.BookingError as exc:
        messages.error(request, str(exc))
    else:
        if send("code", booking, code):
            messages.success(request, "A fresh code is on its way.")
        else:
            messages.error(request, "Email delivery failed. Try again in a minute.")
    return redirect("verify_booking", booking_id)


@login_required
def user_bookings(request):
    bookings = request.user.bookings.select_related("show__movie", "show__screen__theater").exclude(
        status="expired").order_by("-booking_date")
    return render(request, "tickets/user_bookings.html", {"bookings": bookings, "section": "bookings"})


@login_required
def booking_detail(request, booking_id):
    booking = owned(request, booking_id)
    if booking.status == "pending":
        return redirect("verify_booking", booking_id)
    can_cancel = (booking.status == "confirmed" and flow.upcoming().filter(pk=booking.show_id).exists()
                  and not booking.tickets.filter(checked_in_at__isnull=False).exists())
    return render(request, "tickets/booking_detail.html", {"booking": booking, "section": "bookings",
                  "can_cancel": can_cancel})


@login_required
@require_POST
def email_ticket(request, booking_id):
    booking = owned(request, booking_id)
    if booking.status == "confirmed":
        warning = deliver_ticket(booking, origin=request.build_absolute_uri("/"))
        if warning:
            messages.warning(request, warning)
        else:
            messages.success(request, "Your ticket email has been sent.")
    return redirect("booking_detail", booking_id)


@login_required
def generate_ticket_pdf(request, ticket_id=None, booking_id=None):
    tickets = None
    if ticket_id:
        ticket = get_object_or_404(Ticket.objects.select_related("seat", "booking__show__movie",
                                   "booking__show__screen__theater"), ticket_id=ticket_id,
                                   booking__user=request.user, booking__status="confirmed")
        booking, tickets = ticket.booking, [ticket]
    else:
        booking = get_object_or_404(Booking, booking_id=booking_id, user=request.user, status="confirmed")
    response = HttpResponse(ticket_pdf(booking, tickets, origin=request.build_absolute_uri("/")), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="Showtime-{ticket_id or booking_id}.pdf"'
    return response


@login_required
@require_POST
def cancel_booking(request, booking_id):
    owned(request, booking_id)
    try:
        flow.cancel(request.user, booking_id)
    except flow.BookingError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Booking cancelled. Your seats have been released.")
    return redirect("booking_detail", booking_id)
