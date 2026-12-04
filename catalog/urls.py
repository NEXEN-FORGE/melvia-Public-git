from django.urls import path

from . import views

app_name = "catalog"
urlpatterns = [
    path("products/", views.product_list, name="list"),
    path("shop/<str:category_slug>/", views.category_list, name="category"),
    path("brands/<str:slug>/", views.brand_detail, name="brand"),
    path("products/<str:slug>/", views.product_detail, name="detail"),
    path("products/<str:slug>/review/", views.submit_review, name="review"),
    path("favorites/", views.favorites, name="favorites"),
    path("favorites/<int:pk>/toggle/", views.toggle_favorite, name="toggle_favorite"),
]
