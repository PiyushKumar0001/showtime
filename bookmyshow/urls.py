from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import include, path

from tickets import views

admin.site.site_header = "Showtime administration"
admin.site.site_title = "Showtime"
admin.site.index_title = "Cinema operations"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("accounts/signup/", views.signup, name="signup"),
    path("accounts/email/", views.account_email, name="account_email"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", include("tickets.urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
