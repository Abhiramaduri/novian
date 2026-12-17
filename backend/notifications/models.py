from django.db import models

from core.models import TimeStampedModel, UUIDModel


class Notification(UUIDModel):
    class EmailStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        SENT = 'SENT', 'Sent'
        FAILED = 'FAILED', 'Failed'
        SKIPPED = 'SKIPPED', 'Skipped'

    recipient = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='notifications',
    )
    event_type = models.CharField(max_length=50)
    ticket = models.ForeignKey(
        'tickets.Ticket',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='notifications',
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    read_at = models.DateTimeField(null=True, blank=True)
    email_status = models.CharField(
        max_length=15,
        choices=EmailStatus.choices,
        default=EmailStatus.SKIPPED,
    )
    dedupe_key = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(
                fields=['recipient', 'read_at', 'created_at'],
                name='notif_recip_read_created_idx',
            ),
        ]

    def __str__(self):
        return f'{self.recipient_id}: {self.title}'


class NotificationPreference(TimeStampedModel):
    user = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='notification_preferences',
    )
    event_type = models.CharField(max_length=50)
    in_app = models.BooleanField(default=True)
    email = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'event_type'],
                name='uniq_notif_pref_user_event',
            ),
        ]

    def __str__(self):
        return f'{self.user_id} - {self.event_type}'
