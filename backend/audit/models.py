from django.db import models

from core.models import UUIDModel


class AuditLog(UUIDModel):
    actor = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    action = models.CharField(max_length=100)
    object_type = models.CharField(max_length=100)
    object_id = models.CharField(max_length=64)
    changes = models.JSONField(default=dict)
    ip = models.GenericIPAddressField(null=True, blank=True)
    request_id = models.CharField(max_length=64, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['object_type', 'object_id'], name='audit_object_idx'),
            models.Index(fields=['actor', 'created_at'], name='audit_actor_created_idx'),
        ]

    def __str__(self):
        return f'{self.action} on {self.object_type}:{self.object_id}'
