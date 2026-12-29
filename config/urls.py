from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path
from django.views.generic import TemplateView

from billing.views import bill
from reservations import views as desk
from reservations.guest_views import guest_detail, guests
from rooms.views import dashboard, housekeeping, mark_clean

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", TemplateView.as_view(template_name="home.html")),
    path("login/", auth.LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("dashboard/", dashboard),
    path("frontdesk/", desk.frontdesk, name="frontdesk"),
    path("frontdesk/walk-in/", desk.walk_in, name="walk_in"),
    path("frontdesk/<int:pk>/", desk.stay, name="stay"),
    path("frontdesk/<int:pk>/check-in/", desk.check_in, name="check_in"),
    path("frontdesk/<int:pk>/check-out/", desk.check_out, name="check_out"),
    path("frontdesk/<int:pk>/cancel/", desk.close_booking,
         {"new_status": "cancelled"}, name="cancel"),
    path("frontdesk/<int:pk>/no-show/", desk.close_booking,
         {"new_status": "no_show"}, name="no_show"),
    path("housekeeping/", housekeeping, name="housekeeping"),
    path("housekeeping/<int:pk>/clean/", mark_clean, name="mark_clean"),
    path("guests/", guests, name="guests"),
    path("guests/<int:pk>/", guest_detail, name="guest"),
    path("bill/<int:pk>/", bill, name="bill"),
]