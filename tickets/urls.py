from django.urls import path
from . import gate, views

urlpatterns = [
    path("", views.home, name="home"),
    path("cinemas/", views.cinemas, name="cinemas"),
    path("cinemas/<int:theater_id>/", views.cinema, name="cinema"),
    path("movie/<int:movie_id>/", views.movie_detail, name="movie_detail"),
    path("movie/<int:movie_id>/theater/<int:theater_id>/", views.movie_detail, name="theater_shows"),
    path("show/<int:show_id>/select-seats/", views.select_seats, name="select_seats"),
    path("booking/confirmation/", views.booking_confirmation, name="booking_confirmation"),
    path("booking/<uuid:booking_id>/verify/", views.verify_booking, name="verify_booking"),
    path("booking/<uuid:booking_id>/resend/", views.resend, name="resend_code"),
    path("booking/<uuid:booking_id>/", views.booking_detail, name="booking_detail"),
    path("booking/<uuid:booking_id>/email/", views.email_ticket, name="email_ticket"),
    path("booking/<uuid:booking_id>/cancel/", views.cancel_booking, name="cancel_booking"),
    path("booking/<uuid:booking_id>/tickets.pdf", views.generate_ticket_pdf, name="booking_pdf"),
    path("ticket/<uuid:ticket_id>/pdf/", views.generate_ticket_pdf, name="generate_ticket_pdf"),
    path("gate/<uuid:ticket_id>/", gate.check_in, name="gate_check_in"),
    path("my-bookings/", views.user_bookings, name="user_bookings"),
]
