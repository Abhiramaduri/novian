from unicodedata import name
from pyexpat import model
from rest_framework import serializers
from .models import OutboxEvent,IdempotencyRecord

class OutboxEventSerializer(serializers.Serializer):
    class Meta:
        model=OutboxEvent
        fields=(
            'id','event_type','payload','processed_at',
            'attempts','last_error','created_at'
        )
        read_only_fields=fields

class IdempotencyRecordSerializer(serializers.Serializer):
    class Meta:
        model=IdempotencyRecord
        fields=(
            'id','user','key','request_hash','response_status',
            'response_body','expires_at','created_at'
        )
        read_only_fields=fields

class StrictFieldMixin:
    def to_internal_value(self,data):
        if isinstance(data.Mapping):
            allowed={
                name
                for name,field in self.fields.items()
                if not field.read_only
            }
            unknown=sorted(set(data.keys())-allowed)
            if unknown:
                raise serializers.ValidationError(
                    {
                        field:'Unknown or read-only field.'
                        for field in unknown
                    }
                )
        return super().to_internal_value(data)