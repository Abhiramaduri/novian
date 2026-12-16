import uuid

from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.core.validators import MaxValueValidator, MinLengthValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class TicketType(models.TextChoices):
    INCIDENT = 'INCIDENT', 'Incident'
    SERVICE_REQUEST = 'SERVICE_REQUEST', 'Service Request'


class TicketPriority(models.TextChoices):
    P1 = 'P1', 'P1'
    P2 = 'P2', 'P2'
    P3 = 'P3', 'P3'
    P4 = 'P4', 'P4'


class Visibility(models.TextChoices):
    PUBLIC = 'PUBLIC', 'Public'
    INTERNAL = 'INTERNAL', 'Internal'


class TicketCategory(TimeStampedModel):
    class ApprovalType(models.TextChoices):
        NONE = 'NONE', 'None'
        DEPARTMENT_HEAD = 'DEPARTMENT_HEAD', 'Department Head'
        TEAM_MANAGER = 'TEAM_MANAGER', 'Fulfilment Team Manager'

    name = models.CharField(max_length=100)
    parent = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='children',
    )
    ticket_type = models.CharField(max_length=20, choices=TicketType.choices)
    default_team = models.ForeignKey(
        'accounts.SupportTeam',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='default_categories',
    )
    approval_type = models.CharField(
        max_length=20,
        choices=ApprovalType.choices,
        default=ApprovalType.NONE,
    )
    default_priority = models.CharField(
        max_length=2,
        choices=TicketPriority.choices,
        null=True,
        blank=True,
    )
    form_schema = models.JSONField(default=list, blank=True)
    checklist_template = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['ticket_type', 'parent', 'name'],
                nulls_distinct=False,
                name='uniq_category_type_parent_name',
            ),
        ]

    def __str__(self):
        return f'{self.ticket_type}: {self.name}'


class Ticket(TimeStampedModel):
    class Status(models.TextChoices):
        NEW = 'NEW', 'New'
        PENDING_APPROVAL = 'PENDING_APPROVAL', 'Pending Approval'
        ASSIGNED = 'ASSIGNED', 'Assigned'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        PENDING_USER = 'PENDING_USER', 'Pending User'
        PENDING_VENDOR = 'PENDING_VENDOR', 'Pending Vendor'
        RESOLVED = 'RESOLVED', 'Resolved'
        CLOSED = 'CLOSED', 'Closed'
        REJECTED = 'REJECTED', 'Rejected'
        CANCELLED = 'CANCELLED', 'Cancelled'

    number = models.CharField(max_length=12, unique=True)
    type = models.CharField(max_length=20, choices=TicketType.choices)
    title = models.CharField(max_length=200, validators=[MinLengthValidator(5)])
    description = models.TextField(validators=[MinLengthValidator(10)])
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
    )
    priority = models.CharField(max_length=2, choices=TicketPriority.choices)
    priority_overridden = models.BooleanField(default=False)
    category = models.ForeignKey(
        TicketCategory,
        on_delete=models.PROTECT,
        related_name='tickets',
    )
    requester = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='requested_tickets',
    )
    team = models.ForeignKey(
        'accounts.SupportTeam',
        on_delete=models.PROTECT,
        related_name='tickets',
    )
    assignee = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='assigned_tickets',
    )
    related_ticket = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='follow_up_tickets',
    )
    version = models.PositiveIntegerField(default=1)
    reopen_count = models.PositiveIntegerField(default=0)
    first_responded_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    search_vector = SearchVectorField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['team', 'status'], name='ticket_team_status_idx'),
            models.Index(fields=['assignee', 'status'], name='ticket_assignee_status_idx'),
            models.Index(fields=['requester', 'created_at'], name='ticket_req_created_idx'),
            models.Index(fields=['status', 'priority'], name='ticket_status_prio_idx'),
            models.Index(fields=['created_at'], name='ticket_created_idx'),
            GinIndex(fields=['search_vector'], name='ticket_search_gin_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~(
                    models.Q(type='INCIDENT')
                    & models.Q(status__in=['PENDING_APPROVAL', 'REJECTED'])
                ),
                name='chk_incident_no_approval_reject',
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    status__in=[
                        'ASSIGNED',
                        'IN_PROGRESS',
                        'PENDING_USER',
                        'PENDING_VENDOR',
                        'RESOLVED',
                        'CLOSED',
                    ],
                    assignee__isnull=True,
                ),
                name='chk_ticket_status_requires_assignee',
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    status__in=['RESOLVED', 'CLOSED'],
                    resolved_at__isnull=True,
                ),
                name='chk_ticket_resolved_requires_ts',
            ),
            models.CheckConstraint(
                condition=(
                    (models.Q(status='CLOSED') & models.Q(closed_at__isnull=False))
                    | (~models.Q(status='CLOSED') & models.Q(closed_at__isnull=True))
                ),
                name='chk_ticket_closed_at_iff_closed',
            ),
            models.CheckConstraint(
                condition=~models.Q(assignee=models.F('requester')),
                name='chk_ticket_assignee_not_requester',
            ),
        ]

    def __str__(self):
        return f'{self.number} - {self.title}'


class Incident(models.Model):
    class Level(models.TextChoices):
        HIGH = 'HIGH', 'High'
        MEDIUM = 'MEDIUM', 'Medium'
        LOW = 'LOW', 'Low'

    ticket = models.OneToOneField(
        Ticket,
        on_delete=models.PROTECT,
        primary_key=True,
        related_name='incident_detail',
    )
    impact = models.CharField(max_length=10, choices=Level.choices)
    urgency = models.CharField(max_length=10, choices=Level.choices)
    affected_service = models.CharField(max_length=100, null=True, blank=True)

    def __str__(self):
        return f'Incident({self.ticket.number})'


class ServiceRequest(models.Model):
    ticket = models.OneToOneField(
        Ticket,
        on_delete=models.PROTECT,
        primary_key=True,
        related_name='service_request_detail',
    )
    form_data = models.JSONField(default=dict)
    schema_snapshot = models.JSONField(default=list)
    checklist = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f'ServiceRequest({self.ticket.number})'


class Approval(TimeStampedModel):
    class Decision(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.PROTECT,
        related_name='approvals',
    )
    approver = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='approvals',
    )
    decision = models.CharField(
        max_length=10,
        choices=Decision.choices,
        default=Decision.PENDING,
    )
    comment = models.TextField(blank=True, default='')
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['ticket'],
                condition=models.Q(decision='PENDING'),
                name='uniq_pending_approval_per_ticket',
            ),
        ]

    def __str__(self):
        return f'{self.ticket.number} - {self.decision}'


class Resolution(TimeStampedModel):
    class Code(models.TextChoices):
        FIXED = 'FIXED', 'Fixed'
        WORKAROUND = 'WORKAROUND', 'Workaround'
        FULFILLED = 'FULFILLED', 'Fulfilled'
        NOT_REPRODUCIBLE = 'NOT_REPRODUCIBLE', 'Not Reproducible'
        DUPLICATE = 'DUPLICATE', 'Duplicate'
        NO_RESPONSE = 'NO_RESPONSE', 'No Response'

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.PROTECT,
        related_name='resolutions',
    )
    code = models.CharField(max_length=20, choices=Code.choices)
    notes = models.TextField(validators=[MinLengthValidator(10)])
    troubleshooting_steps = models.TextField(blank=True, default='')
    resolved_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='resolutions',
    )
    resolved_at = models.DateTimeField()
    superseded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['ticket'],
                condition=models.Q(superseded_at__isnull=True),
                name='uniq_active_resolution_per_ticket',
            ),
        ]

    def __str__(self):
        return f'{self.ticket.number} - {self.code}'


class TicketComment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.PROTECT,
        related_name='comments',
    )
    author = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='ticket_comments',
    )
    visibility = models.CharField(
        max_length=10,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['ticket', 'created_at'], name='comment_ticket_created_idx'),
        ]

    def __str__(self):
        return f'Comment on {self.ticket.number}'


class TicketAttachment(models.Model):
    class ScanStatus(models.TextChoices):
        SKIPPED = 'SKIPPED', 'Skipped'
        PENDING = 'PENDING', 'Pending'
        CLEAN = 'CLEAN', 'Clean'
        INFECTED = 'INFECTED', 'Infected'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.PROTECT,
        related_name='attachments',
    )
    comment = models.ForeignKey(
        TicketComment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='attachments',
    )
    uploaded_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='uploaded_attachments',
    )
    original_name = models.CharField(max_length=255)
    storage_key = models.CharField(max_length=512, unique=True)
    mime = models.CharField(max_length=127)
    size_bytes = models.BigIntegerField()
    sha256 = models.CharField(max_length=64)
    scan_status = models.CharField(
        max_length=10,
        choices=ScanStatus.choices,
        default=ScanStatus.SKIPPED,
    )
    visibility = models.CharField(
        max_length=10,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(size_bytes__gte=1, size_bytes__lte=10 * 1024 * 1024),
                name='chk_attachment_size_1b_to_10mb',
            ),
        ]

    def __str__(self):
        return self.original_name


class TicketAssignmentHistory(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.PROTECT,
        related_name='assignment_history',
    )
    from_team = models.ForeignKey(
        'accounts.SupportTeam',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )
    to_team = models.ForeignKey(
        'accounts.SupportTeam',
        on_delete=models.PROTECT,
        related_name='+',
    )
    from_agent = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )
    to_agent = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )
    changed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )
    reason = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['ticket', 'created_at'], name='assign_hist_ticket_created_idx'),
        ]


class TicketStatusHistory(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.PROTECT,
        related_name='status_history',
    )
    from_status = models.CharField(max_length=20, null=True, blank=True)
    to_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )
    reason = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['ticket', 'created_at'], name='status_hist_ticket_created_idx'),
        ]


class Feedback(models.Model):
    ticket = models.OneToOneField(
        Ticket,
        on_delete=models.PROTECT,
        related_name='feedback',
    )
    rating = models.SmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name='chk_feedback_rating_1_to_5',
            ),
        ]

    def __str__(self):
        return f'{self.ticket.number}: {self.rating}/5'
