from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.choices import UserRole

# The BDRRMC Chairperson keeps the barangay's hazard maps current; archiving
# stays with the Barangay Secretary.
MAP_MANAGE_ACTIONS = {'create', 'update', 'partial_update'}


class HazardMapPermission(BasePermission):
    """
    - Barangay Secretary: full CRUD, own barangay.
    - BDRRMC Chairperson: can create and edit maps in their own barangay, since
      hazard maps are core DRRM material.
    - Everyone else — Kagawad, BHW, MDRRMO, and Resident — is read-only. Unlike
      SMS broadcasts or evacuation records, hazard map references are genuinely
      public disaster-awareness info, so Resident gets the same read access as
      staff roles here (still barangay-scoped per the standing rule, not
      literally unauthenticated-public).
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        if request.user.role == UserRole.BARANGAY_SECRETARY:
            return True
        if request.user.role == UserRole.BDRRMC_CHAIRPERSON:
            return getattr(view, 'action', None) in MAP_MANAGE_ACTIONS
        return False
