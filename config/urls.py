from django.contrib.auth import views as auth
from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView

from reservations import views as desk
from rooms.views import dashboard, housekeeping, mark_clean
from billing.views import bill

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", TemplateView.as_view(template_name="home.html")),
    path("dashboard/", dashboard),
    path("frontdesk/", desk.frontdesk, name="frontdesk"),
    path("frontdesk/<int:pk>/check-in/", desk.check_in, name="check_in"),
    path("frontdesk/<int:pk>/check-out/", desk.check_out, name="check_out"),
    path("housekeeping/", housekeeping, name="housekeeping"),
    path("housekeeping/<int:pk>/clean/", mark_clean, name="mark_clean"),
    path("bill/<int:pk>/", bill, name="bill"),
    path("login/", auth.LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
]