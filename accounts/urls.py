from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"
urlpatterns = [
    path("account/login/", views.SiteLoginView.as_view(), name="login"),
    path("account/register/", views.register, name="register"),
    path("account/register/verify/", views.register_verify, name="register_verify"),
    path("account/password-change/", views.SitePasswordChangeView.as_view(), name="password_change"),
    path("account/password-reset/", views.password_reset_request, name="password_reset_request"),
    path("account/password-reset/verify/", views.password_reset_verify, name="password_reset_verify"),
    path("account/logout/", LogoutView.as_view(), name="logout"),
    path("account/", views.profile, name="profile"),
]
