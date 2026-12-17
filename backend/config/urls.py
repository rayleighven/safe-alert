# backend/config/urls.py
from django.contrib import admin
from django.urls import include, path, re_path

from core.media import ProtectedMediaView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/', include('core.urls')),
    path('api/', include('households.urls')),
    path('api/', include('evacuation_centers.urls')),
    path('api/', include('announcements.urls')),
    path('api/', include('maps.urls')),
    path('api/', include('situation_reports.urls')),
    path('api/reports/', include('reports.urls')),
    # Uploaded media (avatars, centers, announcements, hazard maps) requires
    # authentication and role/barangay authorization rather than anonymous access.
    re_path(r'^media/(?P<path>.+)$', ProtectedMediaView.as_view(), name='protected-media'),
]
