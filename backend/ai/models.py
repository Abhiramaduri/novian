from django.db import models

from core.models import TimeStampedModel, UUIDModel


class AIConversation(TimeStampedModel):
    user = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='ai_conversations',
    )

    def __str__(self):
        return f'AIConversation({self.id})'


class AIMessage(UUIDModel):
    class Role(models.TextChoices):
        USER = 'USER', 'User'
        ASSISTANT = 'ASSISTANT', 'Assistant'

    conversation = models.ForeignKey(
        AIConversation,
        on_delete=models.PROTECT,
        related_name='messages',
    )
    role = models.CharField(max_length=15, choices=Role.choices)
    content = models.TextField()
    cited_article_ids = models.JSONField(default=list, blank=True)
    helpful = models.BooleanField(null=True, blank=True)
    tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.conversation_id} ({self.role})'


class AISuggestion(TimeStampedModel):
    class FieldName(models.TextChoices):
        CATEGORY = 'category', 'Category'
        IMPACT = 'impact', 'Impact'
        URGENCY = 'urgency', 'Urgency'
        TEAM = 'team', 'Team'

    class Decision(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        REJECTED = 'REJECTED', 'Rejected'
        STALE = 'STALE', 'Stale'

    ticket = models.ForeignKey(
        'tickets.Ticket',
        on_delete=models.PROTECT,
        related_name='ai_suggestions',
    )
    field = models.CharField(max_length=20, choices=FieldName.choices)
    value = models.CharField(max_length=100)
    reason = models.TextField(blank=True, default='')
    model = models.CharField(max_length=100)
    prompt_version = models.CharField(max_length=32)
    ticket_version = models.PositiveIntegerField()
    decision = models.CharField(
        max_length=15,
        choices=Decision.choices,
        default=Decision.PENDING,
    )
    decided_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='ai_suggestion_decisions',
    )

    class Meta:
        indexes = [
            models.Index(fields=['ticket', 'field'], name='ai_suggestion_ticket_field_idx'),
        ]

    def __str__(self):
        return f'{self.ticket.number} - {self.field}: {self.value}'
