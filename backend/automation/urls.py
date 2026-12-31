from backend.config.urls import urlpatterns
from django.urls import path
from .import views

urlpatterns=[
    path('automation/workflow-rules-creation',views.workflow_rules_list_creation_view,name='workflow-rules-list'),
    path('automation/workflow-rules-update',views.workflow_rules_list_update_view,name='workflow-rules-list'),
    path('automation/workflow-execution-logs',views.workflow_execution_list_view,name='workflow-rules-execution-logs')

]