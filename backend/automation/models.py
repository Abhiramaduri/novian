from django.db import models

from core.models import TimeStampedModel, UUIDModel


class WorkflowRule(TimeStampedModel):
    class Trigger(models.TextChoices):
        CREATED = 'CREATED', 'Ticket Created'
        STATUS_CHANGED = 'STATUS_CHANGED', 'Status Changed'
        SLA_WARNED = 'SLA_WARNED', 'SLA Warned'
        SLA_BREACHED = 'SLA_BREACHED', 'SLA Breached'

    name = models.CharField(max_length=150)
    trigger = models.CharField(max_length=20, choices=Trigger.choices)
    conditions = models.JSONField(default=list)
    actions = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    position = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.name


class WorkflowExecution(UUIDModel):
    rule = models.ForeignKey(
        WorkflowRule,
        on_delete=models.PROTECT,
        related_name='executions',
    )
    event = models.ForeignKey(
        'core.OutboxEvent',
        on_delete=models.PROTECT,
        related_name='workflow_executions',
    )
    outcome = models.CharField(max_length=30)
    detail = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['rule', 'event'],
                name='uniq_workflow_exec_rule_event',
            ),
        ]

    def __str__(self):
        return f'{self.rule_id} / {self.event_id}: {self.outcome}'
