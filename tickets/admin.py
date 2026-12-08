from django.contrib import admin
from .models import Movie, Theater, Screen, Show, Seat, Booking, Ticket


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ('title', 'genre', 'language', 'duration', 'release_date')
    search_fields = ('title', 'genre', 'language')
    list_filter = ('genre', 'language', 'release_date')

@admin.register(Theater)
class TheaterAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'pincode')
    search_fields = ('name', 'city')
    list_filter = ('city',)

class SeatInline(admin.TabularInline):
    model = Seat
    extra = 0
    ordering = ("row", "number")


@admin.register(Screen)
class ScreenAdmin(admin.ModelAdmin):
    inlines = (SeatInline,)
    list_display = ('name', 'theater', 'capacity')
    search_fields = ('name', 'theater__name')
    list_filter = ('theater',)

@admin.register(Show)
class ShowAdmin(admin.ModelAdmin):
    list_display = ('movie', 'screen', 'date', 'start_time', 'end_time', 'price')
    search_fields = ('movie__title', 'screen__name', 'screen__theater__name')
    list_filter = ('date', 'movie', 'screen__theater')

@admin.register(Seat)
class SeatAdmin(admin.ModelAdmin):
    list_display = ('screen', 'row', 'number', 'status')
    search_fields = ('screen__name', 'row', 'number')
    list_filter = ('status', 'screen', 'row')

class IssuedRecordAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Booking)
class BookingAdmin(IssuedRecordAdmin):
    list_display = ('booking_id', 'user', 'show', 'booking_date', 'status', 'total_amount')
    search_fields = ('booking_id', 'user__username', 'show__movie__title')
    list_filter = ('status', 'booking_date', 'show__movie')
    exclude = ('otp_digest',)

@admin.register(Ticket)
class TicketAdmin(IssuedRecordAdmin):
    list_display = ('ticket_id', 'booking', 'seat', 'checked_in_at', 'checked_in_by')
    search_fields = ('ticket_id', 'booking__booking_id', 'seat__row', 'seat__number')
    readonly_fields = ('ticket_id',)
