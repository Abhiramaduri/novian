from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel
from tickets.models import TicketPriority, TicketType


class BusinessCalendar(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    timezone = models.CharField(max_length=64, default='Asia/Kolkata')
    is_24x7 = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class WorkingHours(TimeStampedModel):
    calendar = models.ForeignKey(
        BusinessCalendar,
        on_delete=models.PROTECT,
        related_name='working_hours',
    )
    weekday = models.SmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(6)],
    )
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['calendar', 'weekday'],
                name='uniq_working_hours_cal_weekday',
            ),
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F('start_time')),
                name='chk_working_hours_end_after_start',
            ),
        ]

    def __str__(self):
        return f'{self.calendar.name} (day {self.weekday})'


class Holiday(TimeStampedModel):
    calendar = models.ForeignKey(
        BusinessCalendar,
        on_delete=models.PROTECT,
        related_name='holidays',
    )
    date = models.DateField()
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['calendar', 'date'],
                name='uniq_holiday_cal_date',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.date})'


class SLAPolicy(TimeStampedModel):
    name = models.CharField(max_length=100)
    ticket_type = models.CharField(max_length=20, choices=TicketType.choices)
    priority = models.CharField(max_length=2, choices=TicketPriority.choices)
    category = models.ForeignKey(
        'tickets.TicketCategory',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='sla_policies',
    )
    calendar = models.ForeignKey(
        BusinessCalendar,
        on_delete=models.PROTECT,
        related_name='sla_policies',
    )
    response_minutes = models.PositiveIntegerField()
    resolution_minutes = models.PositiveIntegerField()
    warn_percent = models.SmallIntegerField(
        default=75,
        validators=[MinValueValidator(1), MaxValueValidator(99)],
    )
    pause_on_vendor = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['ticket_type', 'priority', 'category'],
                condition=models.Q(is_active=True),
                nulls_distinct=False,
                name='uniq_active_sla_policy',
            ),
            models.CheckConstraint(
                condition=models.Q(response_minutes__gt=0)
                & models.Q(response_minutes__lte=models.F('resolution_minutes')),
                name='chk_sla_policy_minutes_valid',
            ),
            models.CheckConstraint(
                condition=models.Q(warn_percent__gte=1, warn_percent__lte=99),
                name='chk_sla_policy_warn_percent',
            ),
        ]

    def __str__(self):
        return self.name


class SLATracking(TimeStampedModel):
    class Metric(models.TextChoices):
        RESPONSE = 'RESPONSE', 'Response'
        RESOLUTION = 'RESOLUTION', 'Resolution'

    class State(models.TextChoices):
        RUNNING = 'RUNNING', 'Running'
        PAUSED = 'PAUSED', 'Paused'
        STOPPED = 'STOPPED', 'Stopped'
        CANCELLED = 'CANCELLED', 'Cancelled'

    ticket = models.ForeignKey(
        'tickets.Ticket',
        on_delete=models.PROTECT,
        related_name='sla_trackings',
    )
    metric = models.CharField(max_length=15, choices=Metric.choices)
    policy = models.ForeignKey(
        SLAPolicy,
        on_delete=models.PROTECT,
        related_name='trackings',
    )
    calendar = models.ForeignKey(
        BusinessCalendar,
        on_delete=models.PROTECT,
        related_name='trackings',
    )
    target_minutes = models.PositiveIntegerField()
    warn_percent = models.SmallIntegerField(default=75)
    pause_on_vendor = models.BooleanField(default=False)
    state = models.CharField(
        max_length=15,
        choices=State.choices,
        default=State.RUNNING,
    )
    consumed_minutes = models.PositiveIntegerField(default=0)
    running_since = models.DateTimeField(null=True, blank=True)
    warn_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    warned_at = models.DateTimeField(null=True, blank=True)
    breached_at = models.DateTimeField(null=True, blank=True)
    breach_reason = models.CharField(max_length=50, null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['ticket', 'metric'],
                name='uniq_sla_tracking_ticket_metric',
            ),
        ]
        indexes = [
            models.Index(
                fields=['warn_at'],
                condition=models.Q(state='RUNNING'),
                name='sla_running_warn_idx',
            ),
            models.Index(
                fields=['due_at'],
                condition=models.Q(state='RUNNING'),
                name='sla_running_due_idx',
            ),
        ]

    def __str__(self):
        return f'{self.ticket.number} - {self.metric}'


class Escalation(TimeStampedModel):
    sla_tracking = models.ForeignKey(
        SLATracking,
        on_delete=models.PROTECT,
        related_name='escalations',
    )
    level = models.SmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(2)],
    )
    acknowledged_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='acknowledged_escalations',
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['sla_tracking', 'level'],
                name='uniq_escalation_tracking_level',
            ),
        ]

    def __str__(self):
        return f'Escalation L{self.level} ({self.sla_tracking_id})'
