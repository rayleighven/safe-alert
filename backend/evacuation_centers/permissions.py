from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.choices import UserRole

CENTER_KAGAWAD_ALLOWED_FIELDS = {'capacity', 'current_occupancy', 'status'}
# Creating and editing a center is the BDRRMC Chairperson's job too; archiving
# stays with the Barangay Secretary.
CENTER_MANAGE_ACTIONS = {'create', 'update', 'partial_update'}


class EvacuationCenterPermission(BasePermission):
    """
    - Barangay Secretary: full CRUD (encodes the center), own barangay.
    - Barangay Kagawad/Tanod: can only PATCH an EXISTING center, and only
      capacity/current_occupancy/status (enforced via field-filtering in the
      view) — matches "field validation, evacuation center management" from
      the actor list without giving Kagawad the ability to create/archive
      centers outright.
    - BDRRMC Chairperson: can create and edit centers in their own barangay
      (keeping shelters current is part of chairing the DRRM committee);
      archiving stays with the Secretary.
    - Barangay Healthworker: read-only.
    - MDRRMO Officer: read-only, both barangays (queryset-level).
    - Resident: read-only, own barangay only — this is the "public info" a
      resident can see (per the standing barangay-scoping rule, own barangay
      only, not literally public/unauthenticated).
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.method in SAFE_METHODS:
            return True  # everyone can read; barangay scoping happens in get_queryset

        if request.user.role == UserRole.BARANGAY_SECRETARY:
            return True

        if request.user.role == UserRole.BDRRMC_CHAIRPERSON:
            return getattr(view, 'action', None) in CENTER_MANAGE_ACTIONS

        if request.user.role == UserRole.BARANGAY_KAGAWAD_TANOD:
            return getattr(view, 'action', None) in ['update', 'partial_update']

        return False


class DisasterPermission(BasePermission):
    """
    Explicit barangay-isolation and global-disaster policy:
    - All authenticated roles: read-only for their own barangay's disasters
      plus municipality-wide (``barangay=None``) disasters (MDRRMO reads all).
    - MDRRMO Officer: may create, update, and resolve municipality-wide
      (``barangay=None``) disasters (and update/resolve disasters across the
      municipality). Cannot hard-delete disasters via the API.
    - Barangay Secretary, BDRRMC Chairperson: may declare new disasters scoped
      to their own barangay, and update/resolve ONLY their own barangay's
      disasters. They cannot modify or resolve municipality-wide disasters or
      another barangay's disasters, preventing cross-barangay disruption.
    - Barangay Kagawad/Tanod: may declare a new ongoing disaster scoped to
      their own barangay while logging a check-in (create only; resolving or
      editing stays with the Secretary/Chairperson/MDRRMO).
    - Barangay Healthworker, Resident: read-only.
    - Hard deletion (DELETE) is disabled for all API users so active or
      historical evacuation records can never be disrupted or orphaned.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        if request.method == 'DELETE':
            return False
        if request.method == 'POST':
            return request.user.role in [
                UserRole.MDRRMO_OFFICER,
                UserRole.BARANGAY_SECRETARY,
                UserRole.BDRRMC_CHAIRPERSON,
                UserRole.BARANGAY_KAGAWAD_TANOD,
            ]
        return request.user.role in [
            UserRole.MDRRMO_OFFICER,
            UserRole.BARANGAY_SECRETARY,
            UserRole.BDRRMC_CHAIRPERSON,
        ]

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        if request.method == 'DELETE':
            return False
        if request.user.role == UserRole.MDRRMO_OFFICER:
            return True
        if request.user.role in [UserRole.BARANGAY_SECRETARY, UserRole.BDRRMC_CHAIRPERSON]:
            return bool(
                request.user.barangay_id
                and obj.barangay_id is not None
                and obj.barangay_id == request.user.barangay_id
            )
        return False


class EvacuationRecordPermission(BasePermission):
    """
    - Barangay Secretary, Barangay Kagawad/Tanod: full CRUD — field personnel
      logging households checking in/out of a center during an active disaster.
    - Everyone else (authenticated): read-only.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        # Evacuation records contain household location and movement details.
        # Residents can view center information, but not operational rosters.
        if request.user.role == UserRole.RESIDENT:
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.role in [UserRole.BARANGAY_SECRETARY, UserRole.BARANGAY_KAGAWAD_TANOD]
