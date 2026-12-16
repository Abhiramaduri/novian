from django.core.validators import MinLengthValidator
from django.db import models

from core.models import TimeStampedModel


class Department(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    head = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='headed_departments',
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class User(TimeStampedModel):
    class Role(models.TextChoices):
        EMPLOYEE = 'EMPLOYEE', 'Employee'
        AGENT = 'IT_SUPPORT_AGENT', 'IT Support Agent'
        MANAGER = 'IT_MANAGER', 'IT Manager'
        ADMIN = 'SYSTEM_ADMIN', 'System Administrator'

    email = models.EmailField(max_length=254, unique=True)
    full_name = models.CharField(max_length=150)
    password = models.CharField(
        max_length=128,
        validators=[MinLengthValidator(10)],
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.EMPLOYEE,
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='users',
    )
    job_title = models.CharField(max_length=100, blank=True, default='')
    phone = models.CharField(max_length=20, null=True, blank=True)
    timezone = models.CharField(max_length=64, default='Asia/Kolkata')
    is_active = models.BooleanField(default=True)
    is_available = models.BooleanField(default=True)
    last_login = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['role', 'is_active'], name='user_role_active_idx'),
        ]

    def __str__(self):
        return f'{self.full_name} ({self.email})'


class SupportTeam(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    manager = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='managed_teams',
    )
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    auto_assign = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['is_default'],
                condition=models.Q(is_default=True),
                name='uniq_default_support_team',
            ),
        ]

    def __str__(self):
        return self.name


class TeamMembership(TimeStampedModel):
    team = models.ForeignKey(
        SupportTeam,
        on_delete=models.PROTECT,
        related_name='memberships',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='team_memberships',
    )
    last_assigned_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['team', 'user'],
                name='uniq_team_membership',
            ),
        ]

    def __str__(self):
        return f'{self.team.name} - {self.user.email}'
