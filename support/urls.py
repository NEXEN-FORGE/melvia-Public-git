from django.urls import path

from . import views

app_name = "support"
urlpatterns = [
    path("support/new/", views.new_ticket, name="new"),
    path("support/track/", views.track_ticket, name="track"),
    path("support/t/<str:number>/", views.ticket_detail, name="detail"),
    path("support/t/<str:number>/reply/", views.ticket_reply, name="reply"),
]
