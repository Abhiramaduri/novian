from rest_framework import serializers
from .models import WorkflowRule,WorkflowExecution

class WorkflowRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model=WorkflowRule
        fields=(
            'id','name','trigger','conditions','actions','is_active','position','created_at','updated_at'
        )
        read_only_fiels=(
            'id','created_at','updated_at'
        )
    def validate_conditions(self,value):
        if not isinstance(value,list) or not all(isinstance(item,dict)for item in value):
            raise serializers.ValidationError('conditions must be a list of JSON objects.')
        return value
    def validate_actions(self,value):
        if not isinstance(value,list) or not all(isinstance(item,dict)for item in value):
            raise serializers.ValidationError('actions must be a list of JSON objects')
class WorkflowExecutionSerializer(serializers.Serializer):
    class Meta:
        model=WorkflowExecution
        fields=(
            'id','rule','event','outcome','detail','created_at'
        )
        read_only_fields=fields