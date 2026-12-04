from django.contrib import admin

from .models import HuntPage, HuntSettings, Prize, Spin


@admin.register(HuntPage)
class HuntPageAdmin(admin.ModelAdmin):
    list_display = ("label", "key", "url_path", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    ordering = ("sort_order", "id")


@admin.register(HuntSettings)
class HuntSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        ("متن‌های بلیت‌یابی", {"fields": ("panel_title", "intro_text", "sample_text", "hint_button_text", "hint_note", "checklist_title")}),
        ("متن‌های گردونه", {"fields": ("wheel_preview_title", "wheel_preview_text", "wheel_open_title", "phone_placeholder", "spin_button_text", "demo_result_title", "demo_result_text", "second_chance_text", "celebration_sound_enabled")}),
    )

    def has_add_permission(self, request):
        return not HuntSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Prize)
class PrizeAdmin(admin.ModelAdmin):
    list_display = ("label", "kind", "value", "weight", "is_active")
    list_editable = ("weight", "is_active")
    list_filter = ("kind", "is_active")


@admin.register(Spin)
class SpinAdmin(admin.ModelAdmin):
    list_display = ("phone", "sequence", "prize", "forced_empty", "created_at")
    list_filter = ("sequence", "forced_empty", "created_at")
    search_fields = ("phone", "device_id")
    readonly_fields = [field.name for field in Spin._meta.fields]

    def has_add_permission(self, request):
        return False
