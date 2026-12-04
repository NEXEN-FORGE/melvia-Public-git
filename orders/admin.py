from django.contrib import admin

from .models import Coupon, Order, OrderItem, OrderStatusHistory


class ItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("tracking_code", "full_name", "phone", "status", "total", "channel", "created_at")
    list_filter = ("status", "channel")
    search_fields = ("tracking_code", "phone", "full_name")
    inlines = [ItemInline]


admin.site.register(Coupon)
admin.site.register(OrderStatusHistory)
