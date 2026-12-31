from backend.config.urls import urlpatterns
from django.urls import path
from . import views

urlpatterns=[
    path('auth/login/',views.login_view,name='login'),
    path('auth/logout/',views.logout_view,name='logout'),
    path('user/me/',views.me_view,name='current-user'),
    path('user/me/update',views.me_update_view,name='updated-user'),
    path('user/me/availability-update/',views.me_availability_view,name='updated-user-availability'),
    path('user/user-list/',views.user_list_creation,name='user-list'),
    path('user/updated-user/<uuid:pk>',views.user_update_view,name='updated-user-view'),
    path('department/list-create/',views.department_list_create_view,name='create-list-department'),
    path('department/update-department/<uuid:pk>',views.department_update,name='updated-department'),
    path('supportteam/team-details/',views.support_team_view,name='list-update-supportteam'),
    path('supportteam/update/<uuid:pk>',views.update_support_team,name='update-supportteam'),
    path('supportteam/replace-team-members/<uuid:pk>',views.replace_team_members,name='replaced-team-members'),
    path('auth/csrf/',views.csrf_cookie_view,name='auth-csrf')

]