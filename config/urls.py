from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import include, path

from billing.views import bill, invoice
from reservations import views as desk
from reservations.guest_views import guest_detail, guests
from rooms.views import dashboard
from housekeeping import views as hk
from website import views as site
from employees.views import my_work
from maintenance.views import board as maintenance_board
from services.views import board as services_board
from accounting.reports import reports
from accounting.views import finance
from notifications.views import inbox
from reservations.group_views import group_booking
from accounts.views import staff_home
from django.views.generic import TemplateView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", site.home, name="home"),
    path("search/", site.search, name="search"),

    path("login/", site.email_login, name="login"),
    path("register/", site.email_login, name="register"),
    path("staff/login/", auth.LoginView.as_view(
        template_name="login.html", next_page="/my-work/"), name="staff_login"),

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
    path("housekeeping/", hk.board, name="housekeeping"),
    path("housekeeping/generate/", hk.generate, name="generate"),
    path("housekeeping/task/<int:pk>/", hk.task_action, name="task_action"),
    path("housekeeping/found/", hk.found, name="found"),
    path("guests/", guests, name="guests"),
    path("guests/<int:pk>/", guest_detail, name="guest"),
    path("bill/<int:pk>/", bill, name="bill"),
    path("invoice/<int:pk>/", invoice, name="invoice"),
    path("pos/", include("restaurant.urls")),
    path("stock/", include("inventory.urls")),
    path("my-work/", my_work, name="my_work"),
    path("maintenance/", maintenance_board, name="maintenance"),
    path("services/", services_board, name="services"),
    path("finance/", finance, name="finance"),
    path("reports/", reports, name="reports"),
    path("notifications/", inbox, name="notifications"),
    path("frontdesk/group/", group_booking, name="group"),
    path("contact/", site.contact, name="contact"),
    path("staff/", staff_home, name="staff_home"),

    path("preview/", TemplateView.as_view(template_name="soreti_home.html")),
    path("preview/rooms/", TemplateView.as_view(template_name="soreti_rooms.html")),
    path("preview/dining/", site.dining, name="dining"),
    path("subscribe/", site.subscribe, name="subscribe"),
    path("booked/<int:pk>/", site.booked, name="booked"),
    path("password-reset/", auth.PasswordResetView.as_view(), name="password_reset"),
    path("password-reset/done/", auth.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("reset/done/", auth.PasswordResetCompleteView.as_view(), name="password_reset_complete"),

    path("preview/facilities/", TemplateView.as_view(template_name="soreti_facilities.html")),
    path("preview/offers/", TemplateView.as_view(template_name="soreti_offers.html")),
    path("preview/gallery/", TemplateView.as_view(template_name="soreti_gallery.html")),
    path("preview/about/", TemplateView.as_view(template_name="soreti_about.html")),
    path("preview/faq/", TemplateView.as_view(template_name="soreti_faq.html")),
    path("preview/legal/", TemplateView.as_view(template_name="soreti_legal.html")),
        path("search/", site.search, name="search"),
    path("book/<int:pk>/", site.book, name="book"),
    path("my-bookings/", site.my_bookings, name="my_bookings"),
    path("my-bookings/<int:pk>/cancel/", site.request_cancel, name="request_cancel"),
]