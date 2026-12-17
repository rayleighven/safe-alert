from rest_framework.routers import DefaultRouter

from .views import SituationReportViewSet

router = DefaultRouter()
router.register('situation-reports', SituationReportViewSet, basename='situation-report')

urlpatterns = router.urls

\n