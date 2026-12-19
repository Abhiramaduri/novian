from rest_framework import serializers
from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    ticket_number=serializers.CharField(
        source='ticket.number',
        read_only=True,
        allow_null=True
    )
    class Meta:
        model=Notification
        fields=(
            'id','ticket_number','title','body','created_at','read_at','email_status','event_type'
            ,'recipient'
        )
        read_only_fields=fields

class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model=Notification
        fields=(
            'id','user','created_at','updated_at','event_type','in_app','email'
        )
        read_only_fields=(
            'id','created_at','updated_at'
        )
    
class NotificationPreferenceBulkUpdateSerializer(serializers.Serializer):
    preferences=NotificationPreferenceSerializer(
        many=True
    )

