from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import BarangayViewSet, DashboardSummaryView, HealthCheckView

router = DefaultRouter()
router.register('barangays', BarangayViewSet, basename='barangay')

urlpatterns = [
    path('health/', HealthCheckView.as_view(), name='health-check'),
    path('dashboard/summary/', DashboardSummaryView.as_view(), name='dashboard-summary'),
    *router.urls,
]
