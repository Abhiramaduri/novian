import uuid

from django.db import models


class UUIDModel(models.Model):
    """Abstract base model providing a UUIDv4 primary key."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(UUIDModel):
    """Abstract base model providing UUIDv4 PK and UTC created_at/updated_at timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class OutboxEvent(UUIDModel):
    event_type = models.CharField(max_length=100)
    payload = models.JSONField(default=dict)
    processed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(
                fields=['created_at'],
                name='outbox_unprocessed_idx',
                condition=models.Q(processed_at__isnull=True),
            ),
        ]

    def __str__(self):
        return f'{self.event_type} ({self.id})'


class IdempotencyRecord(UUIDModel):
    user = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='idempotency_records',
    )
    key = models.CharField(max_length=255)
    request_hash = models.CharField(max_length=64)
    response_status = models.PositiveSmallIntegerField()
    response_body = models.JSONField(default=dict)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'key'],
                name='uniq_idempotency_user_key',
            ),
        ]

    def __str__(self):
        return f'{self.user_id}:{self.key}'
