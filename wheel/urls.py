from django.urls import path

from . import views

app_name = "wheel"
urlpatterns = [
    # The wheel is embedded in the all-pages ticket panel; there is intentionally no /wheel/ page.
    path("wheel/spin/", views.wheel_spin, name="spin"),
    path("wheel/ticket/", views.ticket, name="ticket"),
    path("wheel/hint/", views.hint, name="hint"),
]
