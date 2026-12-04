from django.contrib import admin

from .models import Brand, Category, Product, ProductCollection, ProductFavorite, ProductImage, ProductVariant, Review, StockMovement


class VariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0
    max_num = 30
    fields = ("color_name", "hex_color", "finish", "image", "stock", "is_active")

    def get_formset(self, request, obj=None, **kwargs):
        kwargs.update(validate_max=True, absolute_max=30)
        return super().get_formset(request, obj, **kwargs)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0
    max_num = 30
    fields = ("image", "caption", "alt_text", "sort_order", "is_active")

    def get_formset(self, request, obj=None, **kwargs):
        kwargs.update(validate_max=True, absolute_max=30)
        return super().get_formset(request, obj, **kwargs)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "brand", "category", "price", "stock", "status", "is_featured", "updated_at")
    list_filter = ("status", "brand", "category", "is_featured")
    search_fields = ("name", "sku")
    readonly_fields = ("created_at", "updated_at")
    inlines = [VariantInline, ProductImageInline]


admin.site.register(Category)
admin.site.register(Brand)
admin.site.register(ProductCollection)
admin.site.register(StockMovement)
admin.site.register(Review)
admin.site.register(ProductFavorite)
