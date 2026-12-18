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
    - MDRRMO Officer: may view all announcements and create announcements
      for one or all barangays, but may edit/archive only announcements they
      posted themselves.
    - Barangay staff: see their own barangay's announcements plus
      municipality-wide announcements, but may only change their own
      barangay's records.
    - Kagawad/Tanod, Healthworker: read-only — see both public and non-public
      announcements.
    - Resident: read-only, PUBLIC announcements only, own barangay and
      municipality-wide announcements (queryset-scoped).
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

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        # MDRRMO can act only on records they posted. Barangay staff can
        # change records assigned to their own barangay.
        if request.user.role == UserRole.MDRRMO_OFFICER:
            return obj.posted_by_id == request.user.pk
        return obj.barangay_id == request.user.barangay_id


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

        # POST is only allowed for sending or retrying/reconciling a broadcast.
        return (
            request.user.role in SMS_SENDER_ROLES
            and getattr(view, 'action', None) in {'create', 'retry', 'reconcile'}
        )
