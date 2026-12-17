from django.db import models

from core.models import TimeStampedModel, UUIDModel


class Problem(TimeStampedModel):
    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        INVESTIGATING = 'INVESTIGATING', 'Investigating'
        KNOWN_ERROR = 'KNOWN_ERROR', 'Known Error'
        RESOLVED = 'RESOLVED', 'Resolved'
        CLOSED = 'CLOSED', 'Closed'

    number = models.CharField(max_length=12, unique=True)
    title = models.CharField(max_length=200)
    description = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    owner = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='owned_problems',
    )
    team = models.ForeignKey(
        'accounts.SupportTeam',
        on_delete=models.PROTECT,
        related_name='problems',
    )
    root_cause = models.TextField(null=True, blank=True)
    workaround = models.TextField(null=True, blank=True)
    permanent_fix = models.TextField(null=True, blank=True)
    article = models.ForeignKey(
        'knowledge.KnowledgeArticle',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='problems',
    )

    def __str__(self):
        return f'{self.number} - {self.title}'


class ProblemIncident(UUIDModel):
    problem = models.ForeignKey(
        Problem,
        on_delete=models.PROTECT,
        related_name='linked_incidents',
    )
    incident = models.OneToOneField(
        'tickets.Incident',
        on_delete=models.PROTECT,
        related_name='problem_link',
    )
    linked_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='linked_problem_incidents',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.problem.number} -> {self.incident_id}'
