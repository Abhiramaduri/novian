from ast import Return
from django.views.decorators.csrf import ensure_csrf_cookie
from django.db import IntegrityError, transaction
from django.core import paginator
from django.db.models import query
from backend.ai import serializer
from time import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.contrib.auth.hashers import check_password, make_password
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny,BasePermission
from rest_framework import status
from .models import Department,User,SupportTeam,TeamMembership
from rest_framework.pagination import PageNumberPagination
from .serializers import UserSerializer,DepartmentSerializer,SupportTeamSerializer,TeamMembershipSerializer,UserCreateSerializer,UserAdminUpdateSerializer,MeUpdateSerializer,AvailabilityUpdateSerializer,LoginSerializer,PasswordResetRequestSerializer,PasswordResetConfirmSerializer,PasswordChangedSuccessfullySerializerm,TeamMembersUpdateSerializer

STAFF_ROLES={
    User.Role.AGENT,
    User.Role.MANAGER,
    User.Role.ADMIN
}

def get_session_user(request):
    user=getattr(request,'user',None)
    if isinstance(user,User) and user.is_active:
        return user
    user_id=request.session.get('user_id')
    if not user_id:
        return None
    return User.objects.filter(id=user_id,is_active=True).first()

class IsSessionAuthenticated(BasePermission):
    def has_permission(self,request,view):
        user=get_session_user(request)
        if user is None:
            return False
        request.account_user=user
        return True

class IsAdminOrManager(IsSessionAuthenticated):
    def has_permission(self,request,view):
        if not super().has_permission(request,view):
            return False
        return request.account_user.role in (User.Role.ADMIN,User.Role.MANAGER)

class IsAgentOrManager(IsSessionAuthenticated):
    def has_permission(self,request,view):
        if not super().has_permission(request,view):
            return False
        return request.account_user.role in (User.Role.AGENT,User.Role.MANAGER)
class IsSystemAdmin(IsSessionAuthenticated):
    def has_permission(self,request,view):
        if not super().has_permission(request,view):
            return False
        return request.account_user.role==User.Role.ADMIN

class IsStaffUser(IsSessionAuthenticated):
    def has_permission(self,request,view):
        if not super().has_permission(request,view):
            return False
        return request.account_user.role in STAFF_ROLES

class IsAgentOrManager(IsSessionAuthenticated):
    def has_object_permission(self,request,view):
        if not super().has_permission(request,view):
            return False
        return request.account_user.role in (User.Role.AGENT,User.Role.MANAGER)

class StandardPagination(PageNumberPagination):
    page_size=25
    page_size_query_param='page_size'
    max_page_size=100

# ─────────────────────────────────────────────────────────
# CSRF
# ─────────────────────────────────────────────────────────
@ensure_csrf_cookie
@api_view(['GET'])
@permission_classes([AllowAny])
def csrf_cookie_view(request):
    return Response(status=status.HTTP_204_NO_CONTENT)
# ─────────────────────────────────────────────────────────
# LOGIN
# ─────────────────────────────────────────────────────────

@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    serializer=LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    email=serializer.validated_data['email'].strip().lower()
    password=serializer.validated_data['password']
    user=User.objects.filter(email__iexact=email).first()

    if user is None or not user.is_active or check_password(password,User.password):
        return Response(
            {'detail':'Invalid User or password'},status=status.HTTP_400_BAD_REQUEST
        )

    request.session.cycle_key()
    request.session['user_id']=str(user.id)
    user.last_login=timezone.now()
    user.save(update_fields=['last_login'])

    return Response(UserSerializer(user).data,status=status.HTTP_200_OK)

# ─────────────────────────────────────────────────────────
# LOGOUT
# ─────────────────────────────────────────────────────────

@api_view(['POST'])
@permission_classes([IsSessionAuthenticated])
def logout_view(request):
    request.session.flush()

    return Response(status=status.HTTP_204_NO_CONTENT)

# ─────────────────────────────────────────────────────────
# Get current User
# ─────────────────────────────────────────────────────────
@api_view(['GET'])
@permission_classes([IsSessionAuthenticated])
def me_view(request):
    user=request.account_user
    return Response(UserSerializer(user).data,status=status.HTTP_200_OK)

# ─────────────────────────────────────────────────────────
# Update  User
# ─────────────────────────────────────────────────────────
@api_view(['PATCH'])
@permission_classes([IsSessionAuthenticated])
def me_update_view(request):
    user=request.account_user
    serializer=MeUpdateSerializer(user,data=request.data,partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()

    return Response(UserSerializer(user).data,status.HTTP_200_OK)
# ─────────────────────────────────────────────────────────
# Update Availability
# ─────────────────────────────────────────────────────────
@api_view(['PATCH'])
@permission_classes([IsSessionAuthenticated])
def me_availability_view(request):
    user=request.account_user
    serializer=AvailabilityUpdateSerializer(user,data=request.data,partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()

    return Response(UserSerializer(user).data,status=status.HTTP_200_OK)

# ─────────────────────────────────────────────────────────
# List Users
# ─────────────────────────────────────────────────────────
@api_view(['POST','GET'])
@permission_classes([IsAdminOrManager])
def user_list_creation(request):
    actor=request.account_user
    if request.method=='POST':
        if actor.role != User.Role.ADMIN:
            return Response({'detail':'Only admins can add users'},status=status.HTTP_403_FORBIDDEN)

        serializer=UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email=serializer._validated_data['email'].strip().lower()
        
        if User.objects.filter(email_is_exact=email).first():
            return Response({'detail':'Email already exists'},status=status.HTTP_409_CONFLICT)

        user=User.objects.create(
            email=email,
            full_name=serializer.validated_data['full_name'],
            role=serializer.validated_data.get('role',User.Role.EMPLOYEE),
            department=serializer.validated_data.get('department'),
            password=make_password(None)
        )
        return Response(UserSerializer(user).data,status=status.HTTP_201_CREATED)

    queryset=User.objects.select_related('department').order_by('full_name')
    if actor.role== User.Role.MANAGER:
        managed_member_ids=TeamMembership.objects.filter(
            team_manager=actor,
        ).values_list('user_id',flat=True)
        queryset=queryset.filter(id_in=managed_member_ids)
    role=request.query_params.get('role')
    if role:
        queryset=queryset.filter(role=role)
    is_active=request.query_params.get('is_active')
    if is_active in ('true','false'):
        queryset=queryset.filter(is_active=(is_active=='true'))
    paginator=StandardPagination()
    page=paginator.paginate_queryset(queryset,request)
    if page is not None:
        return paginator.get_paginated_response(UserSerializer(page,many=True).data)
    return Response(UserSerializer(queryset,many=True).data,status=status.HTTP_200_OK)

# ─────────────────────────────────────────────────────────
# Update User
# ─────────────────────────────────────────────────────────
@api_view(['GET','PATCH'])
@permission_classes([IsSystemAdmin])
def user_update_view(reuqest,pk):
    user=get_object_or_404(User.objects.select_related('department'),pk=pk)
    
    if reuqest.method=='GET':
        return Response(UserSerializer(user).data,status=status.HTTP_200_OK)
    serializer=UserAdminUpdateSerializer(user,data=reuqest.data,partial=True)
    serializer.is_valid(raise_exception=True)

    new_role=serializer.validated_data.get('role',user.role)
    new_active=serializer.validated_data.get('is_active',user.is_active)
    demoting_or_deactivating_admin=(
        user.role==User.Role.ADMIN
        and user.is_active
        and (new_role != User.Role.ADMIN or not new_active)
    )
    if demoting_or_deactivating_admin:
        other_active_admins=User.objects.filter(
            role=User.Role.ADMIN,
            is_active=True,
        ).exclude(pk=user.pk)
        if not other_active_admins.exists():
            return Response(
                {'detail':'Cannot deactivate or demote the last active system administrator.'},
                status=status.HTTP_409_CONFLICT,
            )
    serializer.save()
    return Response(UserSerializer(user).data,status=status.HTTP_200_OK)

# ─────────────────────────────────────────────────────────
#List department,create Department
# ─────────────────────────────────────────────────────────
@api_view(['GET','POST'])
@permission_classes([IsSystemAdmin])
def department_list_create_view(request):
    if request.method=='GET':
        departments=Department.objects.select_related('head').order_by('name')
        return Response(DepartmentSerializer(departments,many=True).data,status=status.HTTP_200_OK)

    if request.account_user.role != User.Role.ADMIN:
        return Response(
            {'detail':'Only Admins are allowed'},
            status=status.HTTP_409_CONFLICT,
        )
    serializer=DepartmentSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        department=serializer.save()
    except IntegrityError:
        return Response({'detail':'A department with this name already exists'},status=status.HTTP_409_CONFLICT)

    return Response(DepartmentSerializer(department).data,status=status.HTTP_201_CREATED)

# ─────────────────────────────────────────────────────────
#Update Department
# ─────────────────────────────────────────────────────────
@api_view(['PATCH'])
@permission_classes([IsSystemAdmin])
def department_update(request,pk):
    department=get_object_or_404(Department.objects.select_relatedobjects('head'),pk=pk)
    serializer=DepartmentSerializer(department,data=request.data,partial=True)
    serializer.is_valid(raise_exception=True)
    
    try:
        serializer.save()
    except IntegrityError:
        return Response({'detail':'A department with this name already exists'},status=status.HTTP_409_CONFLICT)
    
    return Response(serializer.data,status=status.HTTP_200_OK)
# ─────────────────────────────────────────────────────────
#List Support teams,Update Create teams
# ─────────────────────────────────────────────────────────
@api_view(['GET','POST'])
@permission_classes([IsStaffUser])
def support_team_view(request):
    support_team=SupportTeam.objects.select_related('manager')
    return Response(SupportTeamSerializer(support_team,many=True).data,status=status.HTTP_200_OK)

    serializer=SupportTeamSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    support_team=serializer.save()
    
    return Response(SupportTeamSerializer(support_team).data,status=status.HTTP_201_CREATED)

# ─────────────────────────────────────────────────────────
#Update Support teams
# ─────────────────────────────────────────────────────────
@api_view(['PATCH'])
@permission_classes([IsSystemAdmin])
def update_support_team(request,pk):
    support_team=get_object_or_404(SupportTeam.object.select_related('manager'),pk=pk)
    serializer=SupportTeamSerializer(support_team,data=request.data,partial=True)
    serializer.is_valid(raise_exception=True)
    
    serializer.save()
    
    return Response(serializer.data,status=status.HTTP_200_OK)

# ─────────────────────────────────────────────────────────
#Replace Team Members
# ─────────────────────────────────────────────────────────
@api_view(['PUT'])
@permission_classes([IsSystemAdmin])
def replace_team_members(request,pk):
    team=get_object_or_404(SupportTeam,pk=pk)
    serializer=TeamMembersUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user_ids=list(dict.fromkeys(serializer.validated_data['user_ids']))
    users=list(User.objects.filter(id__in=user_ids,is_active=True))
    if len(users) != len(user_ids):
        return Response(
            {'user_ids':['One or more users do not exists or are inactive']},
            status=status.HTTP_400_BAD_REQUEST
        )
    non_staff=[str(u.id)for u in users if u.role not in STAFF_ROLES]
    if non_staff:
        return Response(
            {'user_ids':['Only staff users can be members of a support team.']},
            status=status.HTTP_400_BAD_REQUEST,
        )
    with transaction.atomic():
        TeamMembership.objects.filter(team=team).exclude(user_id__in=user_ids).delete()
        existing_ids=set(
            TeamMembership.objects.filter(team=team).values_list('user_id',flat=True)
        )
        TeamMembership.objects.bulk_create(
            [TeamMembership(team=team,user=u)for u in users if u.id not in existing_ids]
        )
    memberships=TeamMembership.objects.filter(team=team).select_related('user')
    return Response(
        TeamMembershipSerializer(memberships,many=True).data,
        status=status.HTTP_200_OK,
    )
    


    