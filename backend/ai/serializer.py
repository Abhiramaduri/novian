from backend.core.serializer import StrictFieldMixin
from django.core.mail import message
from rest_framework import serializer
from .models import  AIConversation,AIMessage,AISuggestion

class AIConversationSerializer(serializer.ModelSerializer):
    messages=AIMessageSerializer(many=True,read_only=True)
    class Meta:
        model=AIConversation
        fields=(
            'id','user','messages','created_at','updated_at'
        )
        ready_only_fields=fields

class AIMessageSerializer(serializer.ModelSerializer):
    class Meta:
        model=AIMessage
        fields=(
            'id','conversation','role','content','cited_article_ids',
            'helpful','tockens','created_at'
        )
        read_only_fields=fields

class AISuggestionSerializer(serializer.ModelSerializer):
    decided_by_name=serializer.CharField(source='decided_by.full_name',read_only=True,allow_null=True)
    class Meta:
        model=AISuggestion
        fields=(
            'id','ticket','value','reason','model','prompt_version',
            'ticket_version','decision','decided_by','decided_by_name',
            'created_at','updated_by'
        )
        read_only_fields=fields

class AISuggestionDecisionSerializer(serializer.ModelSerializer):
    decsion=serializer.ChoiceField(
        choices=[
            (
                AISuggestion.Decision.ACCEPTED,'Accepted'

            ),
            (
                AISuggestion.Decision.REJECTED,'Rejected'
            )
        ]
    )
class AIResponseRatingSerializer(serializer.Serializer,StrictFieldMixin):
    helpful=serializer.BooleanField()

class AIMessageCreateSerilizer(serializer.Serializer):
    text=serializer.CharField(min_length=1,max_length=2000)