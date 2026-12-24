from rest_framework import serializer
from .models import AuditLog

class AuditLogSerializer(serializer.ModelSerializer):
    actor_name=serializer.CharField(source='actor.full_name',read_only=True)
    actor_email=serializer.Emailfields(source='actor.email',read_only=True)

    class Meta:
        model=AuditLog
        fields=(
            'id','actor','actor_name','actor_email','action','object_type','object_id',
            'changes','ip','request_id','created_at'
        )
        read_only_fields=fields