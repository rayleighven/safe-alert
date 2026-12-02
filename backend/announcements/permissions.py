from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.choices import UserRole

# Every barangay official account may send an SMS broadcast; the municipal
# MDRRMO account and residents may not.
SMS_SENDER_ROLES = [
    UserRole.BARANGAY_SECRETARY,
    UserRole.BDRRMC_CHAIRPERSON,
    UserRole.BARANGAY_KAGAWAD_TANOD,
    UserRole.BARANGAY_HEALTHWORKER,
]


class AnnouncementPermission(BasePermission):
    """
    - Barangay Secretary: full CRUD, own barangay.
    - BDRRMC Chairperson: can publish and edit announcements in their own
      barangay — announcing is part of chairing the barangay DRRM committee.
      Archiving stays with the Secretary.
    - MDRRMO Officer: full CRUD, across both barangays — since their account
      isn't tied to a single barangay, they pick one explicitly per
      announcement (see AnnouncementViewSet._resolve_announcement_barangay).
    - Kagawad/Tanod, Healthworker: read-only — see both public and non-public
      announcements.
    - Resident: read-only, PUBLIC announcements only, own barangay (queryset-scoped).
    """

    PUBLISH_ACTIONS = {'create', 'update', 'partial_update'}

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        if request.user.role == UserRole.BDRRMC_CHAIRPERSON:
            return getattr(view, 'action', None) in self.PUBLISH_ACTIONS
        return request.user.role in [UserRole.BARANGAY_SECRETARY, UserRole.MDRRMO_OFFICER]


class SMSNotificationPermission(BasePermission):
    """
    Sending an SMS broadcast is a single step: the official who creates the
    broadcast is the one who sends it.

    - Barangay Secretary, BDRRMC Chairperson, Barangay Kagawad/Tanod and
      Barangay Healthworker: can send (create) and read, own barangay.
    - MDRRMO Officer: read-only across both barangays (municipal account).
    - Resident: no access to this operational feed.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.role == UserRole.RESIDENT:
            return False

        if request.method in SAFE_METHODS:
            return True

        # POST is the only write method this viewset exposes, and it always
        # creates (and immediately sends) one broadcast.
        return request.user.role in SMS_SENDER_ROLES and getattr(view, 'action', None) == 'create'
