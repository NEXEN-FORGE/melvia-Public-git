from django.urls import path

from . import views

app_name = "orders"
urlpatterns = [
    path("cart/", views.cart_view, name="cart"),
    path("cart/add/<int:pk>/", views.add_to_cart, name="add"),
    path("cart/update/", views.update_cart, name="update"),
    path("cart/coupon/", views.apply_coupon, name="coupon"),
    path("checkout/", views.checkout, name="checkout"),
    path("orders/payment/callback/zarinpal/", views.zarinpal_callback, name="zarinpal_callback"),
    path("orders/payment/callback/snappay/", views.snappay_callback, name="snappay_callback"),
    path("orders/success/<str:code>/", views.success, name="success"),
    path("orders/track/", views.track, name="track"),
]
