from accounts.models import SupportTeam
from django.db.models import CharField, CASCADE
from django.db import models

# Create your models here.
class TicketCategory(models.Model):
    name=CharField(max_length=10,unique=True)
    TICKET_TYPE_CHOICES = (
        ('incident', 'Incident'),
        ('service_request', 'Service Request'),
    )
    ticket_type=models.CharField(max_length=30,choices=TICKET_TYPE_CHOICES)
    parent_id=models.ForeignKey(TicketCategory,null=True,on_delete=CASCADE,max_depth=2,unique=True)
    default_team_id=models.ForeignKey(SupportTeam,on_delete=CASCADE)
    approval_type=models.CharField()
    default_priority=models.CharField(null=True)
    form_schema=models.JSONField()
    checklist_template=models.JSONField()
    is_active=models.BooleanField()