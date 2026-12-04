from django.urls import path

from . import views
from . import welcome

app_name = "core"
urlpatterns = [
    path("healthz", views.healthz, name="healthz"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("welcome/", welcome.welcome_game, name="welcome_game"),
    path("welcome/verify/", welcome.verify_welcome_game, name="welcome_verify"),
    path("home-sections/", views.home_deferred, name="home_deferred"),
    path("", views.home, name="home"),
    path("newsletter/", views.newsletter, name="newsletter"),
    path("pages/<slug:key>/", views.static_page, name="page"),
]
