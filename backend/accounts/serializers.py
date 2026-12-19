from rest_framework.serializers import ModelSerializer
from dataclasses import field
from pyexpat import model
from rest_framework import serializers 
from . models import Department,User,SupportTeam,TeamMembership

class UserSerializer(serializers.ModelSerializers):
    password=serializers.CharField(
        write_only=True,
        min_length=10,
        max_lenght=128,
        required=False
    )
    department_detail=DepartmentSerializer(
        source='department',
        read_only=True
    )
    class Meta:
        model=User
        fields=(
            'id','email','full_name','password','role','department','department_detail','job_title','phone',
            'timezone','is_active','is_available','last_login','created_at','updated_at',
        )
        read_only_fields=(
            'id','department_detail','last_login', 'created_at','updated_at',      
        )

class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model=User
        fields=(
            'id','name','head','is_active','created_at','updated_at'
        )
        read_only_fields=(
            'id','created_at','updated_at'
        )

class SupportTeamSerializer(serializers.ModelSerializer):
    class Meta:
        model=SupportTeam
        fields=(
            'id','name','manager','is_active','is_default','auto_assign','created_at','updated_at'
        )
        read_only_fields=(
            'id','created_at','updated_at'
        )

class TeamMembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model=TeamMembership
        fields=(
            'id','team','user','last_assigned_at','created_at','updated_at'
        )
        read_only_fields=(
            'id','created_at','updated_at'
        )