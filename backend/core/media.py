"""Authorized serving for user-uploaded media files."""

import mimetypes
import posixpath
from pathlib import Path

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.http import FileResponse, Http404
from django.utils import timezone
from django.utils._os import safe_join
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from accounts.models import User
from announcements.models import Announcement
from core.choices import UserRole
from evacuation_centers.models import EvacuationCenter
from maps.models import HazardMap

SAFE_IMAGE_MIME_TYPES = frozenset({
    'image/png',
    'image/jpeg',
    'image/webp',
    'image/gif',
})


def _normalize_media_path(raw_path):
    if not raw_path or '\\' in raw_path:
        raise Http404('Media file not found.')
    stripped = raw_path.lstrip('/')
    normalized = posixpath.normpath(stripped)
    if not normalized or normalized in {'.', '..'} or normalized.startswith('../') or normalized.startswith('/'):
        raise Http404('Media file not found.')
    return normalized


class ProtectedMediaView(APIView):
    """Serve uploaded media only to authenticated, authorized users.

    All files in ``MEDIA_ROOT`` (avatars, evacuation center photos,
    announcement images, and hazard map images) are protected by JWT
    authentication and role/barangay authorization rather than being exposed
    anonymously.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, path):
        relative_path = _normalize_media_path(path)
        self._authorize(request.user, relative_path)

        try:
            full_path = Path(safe_join(str(settings.MEDIA_ROOT), *relative_path.split('/')))
        except SuspiciousFileOperation:
            raise Http404('Media file not found.')

        if not full_path.is_file():
            raise Http404('Media file not found.')

        guessed_type, _ = mimetypes.guess_type(str(full_path))
        is_safe_image = guessed_type in SAFE_IMAGE_MIME_TYPES
        content_type = guessed_type if is_safe_image else 'application/octet-stream'

        response = FileResponse(
            open(full_path, 'rb'),
            content_type=content_type,
            as_attachment=not is_safe_image,
            filename=full_path.name if not is_safe_image else None,
        )
        # Authorization depends on the current user and their current role.
        # Do not let a shared browser cache reuse an image after account changes.
        response['Cache-Control'] = 'private, no-store'
        return response

    @staticmethod
    def _authorize(user, relative_path):
        prefix = relative_path.split('/', 1)[0]

        if prefix == 'profile_avatars':
            target = User.objects.filter(avatar=relative_path).first()
            if target is None:
                raise Http404('Media file not found.')
            is_self = target.pk == user.pk
            is_same_barangay_secretary = (
                user.role == UserRole.BARANGAY_SECRETARY
                and user.barangay_id is not None
                and target.barangay_id == user.barangay_id
            )
            if not (is_self or is_same_barangay_secretary):
                raise PermissionDenied('You do not have permission to access this profile photo.')
            return

        if prefix == 'evacuation_center_photos':
            center = EvacuationCenter.objects.filter(photo=relative_path).first()
            if center is None:
                raise Http404('Media file not found.')
            if center.is_archived and user.role != UserRole.BARANGAY_SECRETARY:
                raise PermissionDenied('This evacuation center photo is archived.')
            if user.role != UserRole.MDRRMO_OFFICER and center.barangay_id != user.barangay_id:
                raise PermissionDenied('You do not have permission to access this evacuation center photo.')
            return

        if prefix == 'hazard_map_images':
            hazard_map = HazardMap.objects.filter(map_image=relative_path).first()
            if hazard_map is None:
                raise Http404('Media file not found.')
            if hazard_map.is_archived and user.role != UserRole.BARANGAY_SECRETARY:
                raise PermissionDenied('This hazard map image is archived.')
            if user.role != UserRole.MDRRMO_OFFICER and hazard_map.barangay_id != user.barangay_id:
                raise PermissionDenied('You do not have permission to access this hazard map image.')
            return

        if prefix == 'announcement_images':
            announcement = Announcement.objects.filter(image=relative_path).first()
            if announcement is None:
                raise Http404('Media file not found.')
            if announcement.is_archived and user.role != UserRole.BARANGAY_SECRETARY:
                raise PermissionDenied('This announcement image is archived.')
            if user.role != UserRole.MDRRMO_OFFICER:
                if announcement.barangay_id is not None and announcement.barangay_id != user.barangay_id:
                    raise PermissionDenied('You do not have permission to access this announcement image.')
            if user.role == UserRole.RESIDENT:
                now = timezone.now()
                if announcement.is_archived or not announcement.is_public:
                    raise PermissionDenied('You do not have permission to access this announcement image.')
                if (
                    (announcement.published_at and announcement.published_at > now)
                    or (announcement.expires_at and announcement.expires_at <= now)
                ):
                    raise PermissionDenied('This announcement image is not currently published.')
            return

        raise Http404('Media file not found.')
