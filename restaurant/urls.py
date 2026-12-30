from django.urls import path

from . import views

urlpatterns = [
    path("", views.pos, name="pos"),
    path("shift/", views.shift_action, name="shift"),
    path("order/<int:pk>/", views.order_detail, name="order"),
    path("receipt/<int:pk>/", views.receipt, name="receipt"),
    path("kitchen/", views.kitchen, name="kitchen"),
    path("kitchen/<int:pk>/", views.kitchen_advance, name="kitchen_advance"),
]