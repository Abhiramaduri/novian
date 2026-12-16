from django.db.models import CASCADE
from os import name
from enum import unique
from django.db import models
# Create your models here.

class User(models.Model):
    email=models.EmailField(unique=True)
    full_name=models.CharField()
    password=models.CharField(max_length=15,min_length=4)
    role=models.CharField()
    department_id=models.ForeignKey(Department,on_delete=models.CASCADE)
    job_title=models.CharField(max_length=50)
    phone=models.IntegerField(max_length=10)
    timezone=models.CharField()
    is_active=models.BooleanField(default=False)
    is_available=models.BooleanField(default=False)
    last_login=models.DateTimeField()

class Department(models.Model):
    name=models.CharField(max_length=50,unique=True)
    head_id=models.ForeignKey(User,on_delete=models.CASCADE)
    is_active=models.BooleanField(default=True)

class SupportTeam(models.Model):
    name=models.CharField(max_length=50,unique=True)
    manager_id=models.ForeignKey(User,on_delete=CASCADE)
    is_active=models.BooleanField(default=True)
    is_default=models.BooleanField(default=True)
    auto_assign=models.BooleanField(default=True)

class TeamMembership(models.Model):
    team_id=models.ForeignKey(SupportTeam,on_delete=CASCADE)
    user_id=models.ForeignKey(User,on_delete=CASCADE)
    last_assigned_at=models.DateTimeField(null=True)