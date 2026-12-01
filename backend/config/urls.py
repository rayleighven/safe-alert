# backend/config/urls.py
from django.contrib import admin
from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/', include('core.urls')),
    path('api/', include('households.urls')),
    path('api/', include('evacuation_centers.urls')),
    path('api/', include('announcements.urls')),
    path('api/', include('maps.urls')),
    path('api/reports/', include('reports.urls')),
]

# Uploaded photos are public content (profiles, announcements, maps, centers).
# Keep the same media route in every environment so API-generated image URLs
# remain usable when DEBUG is disabled. Production deployments can point
# MEDIA_URL at a CDN/object store without changing API or frontend code.
urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]
