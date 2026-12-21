from pyexpat import model
from rest_framework import serializers
from .models import Problem,ProblemIncident

class ProblemSerializer(serializers.ModelSerializer):
    owner_name=serializers.CharField(source='owner.full_name',read_only=True)
    team_name=serializers.CharField(source='team.name',read_only=True)
    article_title=serializers.CharField(source='artcile.title',read_only=True,allow_null=True)

    class Meta:
        model=ProblemSerializer
        fields=(
            'id','number','title','description','status','owner','owner_name',
            'team','team_name','root_cause','workaround','permanent_fix','article',
            'article_title','created_at','updated_at'
        )
        read_only_fields=fields

class ProblemCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model=Problem
        fields=(
            'title','description','status','owner','team','root_cause','workaround',
            'permanent_fix','article'
        )
class ProblemIncidentSerializer(serializers.ModelSerializer):
    ticket_number=serializers.CharField(source='incident.ticket.number',read_only=True)
    ticket_title=serializers.CharField(source='incident.ticket.title',read_only=True)
    linked_by_name=serializers.CharField(source='linked_by.full_name',read_only=True)

    class Meta:
        model=ProblemIncident
        fields=(
            'id','problem','incident','linked_by','linked_by_name','ticket_number',
            'ticket_title','created_at',
        )
        read_only_fields=fields