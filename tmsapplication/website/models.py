
from django.db import models


class HomePageContent(models.Model):
    """
    Main homepage content.
    Only one homepage configuration should be maintained.
    """

    # SEO
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.TextField(blank=True)

    # HERO SECTION
    hero_badge = models.CharField(max_length=150, blank=True)
    hero_heading = models.CharField(max_length=255, blank=True)
    hero_highlight = models.CharField(max_length=255, blank=True)
    hero_description = models.TextField(blank=True)
    hero_background = models.ImageField(
        upload_to="website/hero/",
        blank=True,
        null=True
    )

    hero_primary_text = models.CharField(
        max_length=100, blank=True
    )
    hero_primary_url = models.CharField(
        max_length=255, blank=True
    )
    hero_primary_icon = models.CharField(
        max_length=100, blank=True
    )

    hero_secondary_text = models.CharField(
        max_length=100, blank=True
    )
    hero_secondary_url = models.CharField(
        max_length=255, blank=True
    )
    hero_secondary_icon = models.CharField(
        max_length=100, blank=True
    )

    # ABOUT SECTION
    about_eyebrow = models.CharField(max_length=150, blank=True)
    about_heading = models.CharField(max_length=255, blank=True)
    about_highlight = models.CharField(max_length=255, blank=True)
    about_description = models.TextField(blank=True)

    # FEATURES SECTION
    features_eyebrow = models.CharField(max_length=150, blank=True)
    features_heading = models.CharField(max_length=255, blank=True)
    features_highlight = models.CharField(max_length=255, blank=True)
    features_description = models.TextField(blank=True)

    # SERVICES SECTION
    services_eyebrow = models.CharField(max_length=150, blank=True)
    services_heading = models.CharField(max_length=255, blank=True)
    services_highlight = models.CharField(max_length=255, blank=True)
    services_description = models.TextField(blank=True)

    # CTA SECTION
    cta_heading = models.CharField(max_length=255, blank=True)
    cta_description = models.TextField(blank=True)
    cta_button_text = models.CharField(max_length=100, blank=True)
    cta_button_url = models.CharField(max_length=255, blank=True)
    cta_button_icon = models.CharField(max_length=100, blank=True)

    # FOOTER
    footer_description = models.TextField(blank=True)

    # AI ASSISTANT
    ai_name = models.CharField(
        max_length=100,
        default="Varsha AI Assistant"
    )
    ai_status_text = models.CharField(
        max_length=100,
        default="Online"
    )
    ai_welcome_title = models.CharField(
        max_length=255,
        blank=True
    )
    ai_welcome_text = models.TextField(blank=True)
    ai_first_message = models.TextField(blank=True)
    ai_disclaimer = models.CharField(max_length=255, blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Homepage Content"
        verbose_name_plural = "Homepage Content"

    def __str__(self):
        return "Homepage Configuration"


class HomePageStat(models.Model):

    homepage = models.ForeignKey(
        HomePageContent,
        on_delete=models.CASCADE,
        related_name="stats"
    )

    icon = models.CharField(max_length=100, blank=True)
    value = models.CharField(max_length=100)
    label = models.CharField(max_length=150)

    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Homepage Statistic"
        verbose_name_plural = "Homepage Statistics"

    def __str__(self):
        return f"{self.value} - {self.label}"


class HomePageTrustItem(models.Model):

    homepage = models.ForeignKey(
        HomePageContent,
        on_delete=models.CASCADE,
        related_name="trust_items"
    )

    text = models.CharField(max_length=255)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Trust Indicator"
        verbose_name_plural = "Trust Indicators"

    def __str__(self):
        return self.text


class HomePageFeature(models.Model):

    homepage = models.ForeignKey(
        HomePageContent,
        on_delete=models.CASCADE,
        related_name="features"
    )

    icon = models.CharField(max_length=100, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    link_text = models.CharField(max_length=100, blank=True)
    link_url = models.CharField(max_length=255, blank=True)

    open_assistant = models.BooleanField(default=False)

    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Homepage Feature"
        verbose_name_plural = "Homepage Features"

    def __str__(self):
        return self.title


class HomePageService(models.Model):

    homepage = models.ForeignKey(
        HomePageContent,
        on_delete=models.CASCADE,
        related_name="services"
    )

    icon = models.CharField(max_length=100, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Homepage Service"
        verbose_name_plural = "Homepage Services"

    def __str__(self):
        return self.title


class HomePageAISuggestion(models.Model):

    homepage = models.ForeignKey(
        HomePageContent,
        on_delete=models.CASCADE,
        related_name="ai_suggestions"
    )

    text = models.CharField(max_length=255)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "AI Assistant Suggestion"
        verbose_name_plural = "AI Assistant Suggestions"

    def __str__(self):
        return self.text
