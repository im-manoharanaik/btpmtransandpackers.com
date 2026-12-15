from django.db import models
from main.models import CustomUser
from tmsapplication import settings


class Webhook(models.Model):
    name = models.CharField(max_length=100)
    url = models.URLField()
    is_active = models.BooleanField(default=True)
    secret_key = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class WebhookLog(models.Model):
    webhook = models.ForeignKey(
        Webhook,
        on_delete=models.CASCADE
    )

    event = models.CharField(max_length=100)

    payload = models.JSONField()

    response_status = models.IntegerField(
        null=True,
        blank=True
    )

    response_body = models.TextField(
        null=True,
        blank=True
    )

    is_success = models.BooleanField(
        default=False
    )

    retry_count = models.IntegerField(
        default=0
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    # =====================================================
    # NOTIFICATION
    # =====================================================

    NOTIFICATION_TYPES = [
        ('INFO', 'Information'),
        ('SUCCESS', 'Success'),
        ('WARNING', 'Warning'),
        ('ERROR', 'Error'),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='webhook_logs'
    )

    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPES,
        default='INFO'
    )

    title = models.CharField(
        max_length=255,
        blank=True,
        default=''
    )

    message = models.TextField(
            blank=True,
            default=''
            )

    reference_type = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    reference_id = models.PositiveIntegerField(
        blank=True,
        null=True
    )

    is_read = models.BooleanField(
        default=False
    )

    # =====================================================
    # META
    # =====================================================

    class Meta:
        ordering = ['-created_at']

    # =====================================================
    # STRING
    # =====================================================

    def __str__(self):
        recipient_name = (
            self.recipient.username
            if self.recipient
            else 'No Recipient'
        )

        return f"{recipient_name} - {self.title}"