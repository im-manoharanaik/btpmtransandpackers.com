
from django.contrib import admin

from .models import (
    HomePageContent,
    HomePageStat,
    HomePageTrustItem,
    HomePageFeature,
    HomePageService,
    HomePageAISuggestion,
)


class HomePageStatInline(admin.TabularInline):
    model = HomePageStat
    extra = 1


class HomePageTrustItemInline(admin.TabularInline):
    model = HomePageTrustItem
    extra = 1


class HomePageFeatureInline(admin.StackedInline):
    model = HomePageFeature
    extra = 1


class HomePageServiceInline(admin.StackedInline):
    model = HomePageService
    extra = 1


class HomePageAISuggestionInline(admin.TabularInline):
    model = HomePageAISuggestion
    extra = 1


@admin.register(HomePageContent)
class HomePageContentAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "hero_heading",
        "is_active",
        "updated_at",
    )

    list_filter = ("is_active",)
    search_fields = ("hero_heading", "meta_title")

    inlines = [
        HomePageStatInline,
        HomePageTrustItemInline,
        HomePageFeatureInline,
        HomePageServiceInline,
        HomePageAISuggestionInline,
    ]

    fieldsets = (
        ("SEO Settings", {
            "fields": (
                "meta_title",
                "meta_description",
            )
        }),

        ("Hero Section", {
            "fields": (
                "hero_badge",
                "hero_heading",
                "hero_highlight",
                "hero_description",
                "hero_background",
                (
                    "hero_primary_text",
                    "hero_primary_url",
                    "hero_primary_icon",
                ),
                (
                    "hero_secondary_text",
                    "hero_secondary_url",
                    "hero_secondary_icon",
                ),
            )
        }),

        ("About Section", {
            "fields": (
                "about_eyebrow",
                "about_heading",
                "about_highlight",
                "about_description",
            )
        }),

        ("Features Section", {
            "fields": (
                "features_eyebrow",
                "features_heading",
                "features_highlight",
                "features_description",
            )
        }),

        ("Services Section", {
            "fields": (
                "services_eyebrow",
                "services_heading",
                "services_highlight",
                "services_description",
            )
        }),

        ("Call To Action", {
            "fields": (
                "cta_heading",
                "cta_description",
                "cta_button_text",
                "cta_button_url",
                "cta_button_icon",
            )
        }),

        ("Footer", {
            "fields": ("footer_description",)
        }),

        ("AI Assistant", {
            "fields": (
                "ai_name",
                "ai_status_text",
                "ai_welcome_title",
                "ai_welcome_text",
                "ai_first_message",
                "ai_disclaimer",
            )
        }),

        ("Settings", {
            "fields": ("is_active",)
        }),

        ("Audit Information", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )

    readonly_fields = ("created_at", "updated_at")

    def has_add_permission(self, request):
        if HomePageContent.objects.exists():
            return False
        return super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False
