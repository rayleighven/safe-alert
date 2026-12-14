from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .tokens import SessionTokenRefreshView
from .views import (
    AuditLogViewSet,
    ChangePasswordView,
    LoginView,
    LogoutView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    ProfileView,
    UserAdminViewSet,
)

router = DefaultRouter()
router.register('users', UserAdminViewSet, basename='user-admin')
router.register('audit-logs', AuditLogViewSet, basename='audit-log')

urlpatterns = [
    path('login/', LoginView.as_view(), name='login'),
    path('login/refresh/', SessionTokenRefreshView.as_view(), name='login-refresh'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('password-reset/request/', PasswordResetRequestView.as_view(), name='password-reset-request'),
    path('password-reset/confirm/', PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    path('profile/', ProfileView.as_view(), name='profile'),
    path('profile/change-password/', ChangePasswordView.as_view(), name='change-password'),
    path('', include(router.urls)),
]
