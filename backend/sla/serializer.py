from calendar import calendar
from rest_framework import serializers
from .models import BusinessCalendar,WorkingHours,Holiday,SLAPolicy,SLATracking,Escalation

class BusinessCalendarSerializer(serializers.ModelSerializer):
    working_hours=WorkingHoursSerializer(many=True,read_only=True)
    holiday=HolidaySerializer(many=True,read_only=True)
    class Meta:
        model=BusinessCalendar
        fields=(
            'id','name','working_hours','timezone','is_24X7','holiday','created_at',
            'updated_at'
        )
        read_only=(
            'id','working_hours','holiday','created_at','updated_at'
        )

class HolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model=Holiday
        fields=(
            'id','calender','date','name','created_at','updated_at')
        read_only_fields=('id','created_at','updated_at')

    
class WorkingHoursSerializer(serializers.ModelSerializer):
    class Meta:
        model=WorkingHours
        fields=(
            'id','calender','weekday','start_time','end_time','created_at','updated_at'
        )
        read_only_fields=(
            'id','created_at','updated_at'

        )
    def validate(self,attrs):
        start_time=attrs.get('start_time',getattr(self.instance,'start_time',None))
        end_time=attrs.get('end_time',getattr(self.instance,'end_time',None))
        if start_time is not None and end_time is not None and end_time <= start_time:
            raise serializers.ValidationError(
                {'end_time':'end_time must be after start_time.'}
            )
        return attrs
    
class Holiday(serializers.ModelSerializer):
    class Meta:
        model=Holiday
        fields=(
            'id','calender','date','name','created_at','updated_at'
        )
        read_only_fields='id','created_at','updated_at'

class SLATracking(serializers.ModelSerializer):
    ticket_number=serializers.CharField(source='ticket.number',read_only=True)
    policy_name=serializers.CharField(source='policy.name',read_only=True)
    class Meta:
        model=SLATracking
        fields=(
            'id','ticket','ticket_number','policy','policy_name','metric','calender',
            'target_minutes','warn_percent','pause_on_vendor','state','consumed_minutes',
            'running_since','warn_at','due_at','warned_at','breached_at','breach_reason',
            'stopped_at','created_at','updated_at'
        )
        read_only_fields=fields

class Escalation(serializers.ModelSerializer):
    sla_tracking_id=serializers.CharField(source='sla_tracking.id',read_only=True)
    acknowledged_by_name=serializers.CharField(source='acknowledged_by.full_name',read_only=True)
    class Meta:
        model=Escalation
        fields=(
        'id','sla_tracking','sla_tracking_id','acknowledges_by','acknowledged_by_name',
        'acknowledged_at','created_at','updated_at'
        )
        read_only_fields=fields

class SLAPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model=SLAPolicy
        fields=(
            'id','name','ticket_type','priority','category','calender',
            'response_minutes','resolution_minutes','warn_percent',
            'pause_on_vendor','is_active','created_at','updated_at'
        )
        read_only_fields=(
            'id','created_at','updated_at'
        )
    
    def validate(self,attrs):
        response_minutes=attrs.get(
            'response_minutes',
            getattr(self.instance,'reponse_minutes',None),
        )
        resolution_minutes=attrs.get(
            'resolution_minutes',
            getattr(self.instance,'resolution_minutes',None)
        )
        if response_minutes is not None and response_minutes <=0:
            raise serializers.ValidationError(
                {'response_minutes':'response_minutes must be greater than 0.'}
            )
        if(
            response_minutes is not None  and resolution_minutes is not None and resolution_minutes>resolution_minutes
           
        ):
            raise serializers.ValidationError(
                {
                    'response_minutes':(
                        'respons_minutes must be less than or equal to resolution_minutes.'
                    )
                }
            )
        return attrs