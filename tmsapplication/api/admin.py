from django.contrib import admin
from .models import Webhook, WebhookLog


# =========================
# WEBHOOK ADMIN
# =========================
@admin.register(Webhook)
class WebhookAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "url", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "url")
    readonly_fields = ("created_at",)


# =========================
# WEBHOOK LOG ADMIN
# =========================
@admin.register(WebhookLog)
class WebhookLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "webhook",
        "event",
        "response_status",
        "is_success",
        "retry_count",
        "created_at"
    )

    list_filter = ("is_success", "event")
    search_fields = ("event", "webhook__name")
    readonly_fields = ("created_at", "payload", "response_body")

    ordering = ("-created_at",)