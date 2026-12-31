from django.shortcuts import render
from .models import WorkflowRule,WorkflowExecution
from .serializers import WorkflowRuleSerializer,WorkflowExecutionSerializer
from rest_framework import status
from django.shortcuts import get_object_or_404
from time import timezone
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from backend.ai import serializer
from rest_framework.decorators import api_view, permission_classes
# Create your views here.
from accounts.views import IsSystemAdmin, StandardPagination

# ─────────────────────────────────────────────────────────
# List workflow rules(creattion)
# ─────────────────────────────────────────────────────────
@api_view(['GET','POST'])
@permission_classes([IsSystemAdmin])
def workflow_rules_list_creation_view(request):
    if request.method=='GET':
        rules=WorkflowRule.objects.order_by('position','created_by')
        return Response(WorkflowRuleSerializer(rules,many=True).data,status=status.HTTP_200_OK)
    serializer=WorkflowRuleSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    rule=serializer.save()

    return Response(WorkflowRuleSerializer(rules).data,status=status.HTTP_201_CREATED)

# ─────────────────────────────────────────────────────────
# Update Workflow rule
# ─────────────────────────────────────────────────────────
@api_view(['PATCH'])
@permission_classes([IsSystemAdmin])
def workflow_rules_list_update_view(request,pk):
    rule=get_object_or_404(WorkflowRule,pk=pk)
    serializer=WorkflowRuleSerializer(rule,data=request.data,partial=True)
    serializer.is_valid(raise_execption=True)
    serializer.save()

    return Response(serializer.data,status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsSystemAdmin])
def workflow_execution_list_view(request,pk):
    rule=get_object_or_404(WorkflowRule,pk=pk)
    executions=(
        WorkflowExecution.objects.filter(rule=rule)
        .select_related('rule')
        .order_by('-created_at')
    )
    paginator=StandardPagination()
    page=paginator.paginate_queryset(executions,request)
    if page is not None:
        return paginator.get_paginated_response(
            WorkflowRuleSerializer(page,many=True).data
        )
    return Response(WorkflowExecutionSerializer(executions,many=True).data,status=status.HTTP_200_OK)