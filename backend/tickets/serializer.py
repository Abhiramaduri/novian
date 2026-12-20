from django.contrib.messages import error
from django.db.models.query import QuerySet
from importlib.metadata import requires, version
from unicodedata import category
from secrets import choice
from backend.tickets.models import ServiceRequest, Visibility
from rest_framework import serializers
from .models import TicketCategory,Ticket,Incident,ServiceRequest,TicketType,TicketPriority,Resolution,Approval,TicketComment,TicketAttachment,TicketAssignmentHistory,TicketStatusHistory,Feedback

class TicketCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model=TicketCategory
        fields=(
            'id','created_at','updated_at','is_active','name','parent','ticket_type','default_team','approval_type',
            'default_priority','form_schema','checklist_template',
        )
        read_only_fields=(
            'id','created_at','updated_at'
        )

class TicketSerializer(serializers.ModelSerializer):
    category_name=serializers.CharField(
        source='category.name',
        read_only=True
    )
    requester_name=serializers.CharField(
        source='requester.full_name',
        read_only=True
    )
    team_name=serializers.CharField(
        source='team.name',
        read_only=True
    )
    assignee_name=serializers.CharField(
        source='assignee.full_name',
        read_only=True,
        allow_null=True
    )
    incident_detail=IncidentdetailSerializer(
        read_only=True
    )
    service_request_detail=ServiceRequestDetailSerializer(
        read_only=True
    )
    class Meta:
        model=Ticket
        fields=(
            'id','number','type','title','description','status','priority',
            'priority_overridden','category','requester','team','assignee',
            'related_ticket','version','reopen_count','first_responded_at',
            'resolved_at','closed_at','category_name','requester_name',
            'team_name','assignee_name','incident_detail','service_request_detail',
            'created_at','updated_at'
        )
        read_only_fields=fields

class IncidentdetailSerializer(serializers.ModelSerializer):
    class Meta:
        model=Incident
        fields=(
            'impact','ticket','urgency','affected_service'
        )
        
class ServiceRequestDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model=ServiceRequest
        fields=(
            'ticket','schema_snapshot','checklist','form_data'
        )

class TicketCreteSerializer(serializers.Serializer):
    type=serializers.CharField(choices=TicketType.choices)
    category=serializers.PrimaryKeyRelatedField(
        queryset=TicketCategory.objects.filter(
            is_active=True
        )
    )
    title=serializers.CharField(min_length=5,max_length=200)
    description=serializers.CharField(min_length=10,max_length=10000)
    impact=serializers.ChoiceField(
        choices=Incident.Level.choices,required=False
    )
    urgeny=serializers.CharField(
        choices=Incident.Level.choices,required=False
    )
    affected_service=serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    form_data=serializers.JSONField(required=False,default=dict)
    related_ticket=serializers.PrimaryKeyRelatedField(
        queryset=Ticket.objects.all(),required=False,allow_null=True
    )
    def validate(self,attrs):
        ticket_type=attrs['type']
        category=attrs['category']

        if category.ticket_type != ticket_type:
            raise serializers.ValidationError(
                {'category':'Category ticket_type does not match ticket type.'}
            )
        if ticket_type==TicketType.INCIDENT:
            errors={}
            if 'impact' not in attrs:
                errors['impact']='Impact is required for incidents.'
            if 'urgency' not in attrs:
                errors['urgency']='Urgency is required for incident.'
            if errors:
                raise serializers.ValidationError(errors)
            elif ticket_type==TicketType.SERVICE_REQUEST:
                if not isinstance(attrs.get('form_data'.{}),dict):
                    raise serializers.ValidationError(
                        {'form_data':'form_data must be a JSON object.'}
                    )
                    return attrs
            
class TicketUpdateSerializer(serializers.ModelSerializer):
    version=serializers.IntegerField(min_value=1,required=True)
    class Meta:
        model=Ticket
        fields=(
            'title','description','category','version'
        )
class TicketVersionSerializer(serializers.Serializer):
    version=serializers.IntegerField(min_value=1)

class TicketAssginSerializer(serializers.Serializer):
    team_id=serializers.IntegerField(min_value=1,required=False)
    assignee_id=serializers.IntegerField(min_value=1,required=False)
    reason=serializers.CharField(required=False,allow_blank=True)
    version=serializers.IntegerField(min_value=1)

class TicketPriorityOverrideSerializer(serializers.Serializer):
    priority=serializers.ChoiceField(choices=TicketPriority.choices)
    reason=serializers.CharField(min_length=1,max_length=2000,required=False)
    version=serializers.IntegerField(min_length=1)
    
class TicketTransitionSerializer(serializers.Serializer):
    to_status=serializers.ChoiceField(choice=Ticket.Status.choices)
    reason=serializers.CharField(required=False,allow_blank=True)
    comment=serializers.CharField(required=False)    
    version=serializers.IntegerField(min_value=1)

class TicketResolvedSerializer(serializers.Serializer):
    code=serializers.ChoiceField(choices=Resolution.Code.choices)
    notes=serializers.CharField(min_length=10)
    troubleshooting_steps=serializers.CharField(required=False,allow_blank=True,default='')
    version=serializers.IntegerField(min_value=1)

class TicketReopenSerializer(serializers.Serializer):
    reason=serializers.CharField(min_length=1)
    version=serializers.IntegerField(min_value=1)

class TicketCheckListUpdateSerializer(serializers.Serializer):
    key=serializers.CharField(max_length=100)
    done=serializers.BooleanField()
    version=serializers.IntegerField(min_value=1)

class ApprovalSerializer(serializers.ModelSerializer):
    ticket_number=serializers.CharField(source='ticket.number',read_only=True)
    approver_name=serializers.CharField(source='approver.full_name',read_only=True)
    
    class Meta:
        Model=Approval
        fields=(
            'id','ticket','approver','decsion','comment','decided_at','ticket_number',
            'approver_name','created_at','updated_at'
        )
        read_only_fields=fields

class ApprovalDecisionSerializers(serializers.Serializer):
    decision=serializers.CharField(choices=[
        (
            Approval.Decision.APPROVED,'Approved'
        ),
        (
            Approval.Decision.REJECTED,'Rejected'
        )
    ])
    
    comment=serializers.CharField(required=False,allow_blank=True,default='')

class ResoultionSerializer(serializers.ModelSerializer):
    resolved_by_name=serializers.CharField(source='resolved_by.full_name',read_only=True,allow_null=True)

    class Meta:
        model=Resolution
        fields=(
            'id','ticket','code','notes','troubleshooting_steps','resolved_by','resolved_at',
            'resolved_by_name','superseded_at','created_at','updated_at'    
            )
        read_only_fields=fields

class TicketCommentSerializer(serializers.ModelSerializer):
    author_name=serializers.CharField(source='author.full_name',read_only=True)

    class Meta:
        model=TicketComment

        fields=(
            'id','ticket','author','author_name','visibility','body','created_at','updated_at'        
        )

        read_only_fields=fields

class TicketAttachmentSerializer(serializers.ModelSerializer):
    uploaded_by_name=serializers.CharField(source='uploaded_by.full_name',read_only=True)

    class Meta:
        model=TicketAttachment

        fields=(
            'id','ticket','comment','uploaded_by','uploaded_by_name','original_name','storage_key',
            'mime','size_bytes','sha256','scan_status','visibility','created_at','updated_at'
        )

        read_only_fields=fields

class TicketAttachmentUploadAttachment(serializers.Serializer):
    file=serializers.FileField()
    visibilty=serializers.ChoiceField(
        choices=Visibility.choices,
        default=Visibility.PUBLIC
    )
    comment=serializers.PrimaryKeyRelatedField(
        queryset=TicketComment.objects.all(),
        required=False,
        allow_null=True
    )

class TicketAssignmentHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model=TicketAssignmentHistory
        fields=(
            'id','ticket','from_team','to_team','from_agent','to_agent',
            'changed_by','reason','created_at'
        )
        read_only_fields=fields

class TicketStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model=TicketStatusHistory
        fields=(
            'id','ticket','from_status','to_status',
            'changed_by','reason','created_at'
        )
        read_only_fields=fields

class FeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model=Feedback
        fields=(
            'id','ticket','rating','comment','created_at','updated_at'
        )
        read_only_fields=fields

