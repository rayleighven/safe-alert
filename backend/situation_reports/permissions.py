from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.choices import UserRole


REPORT_READ_ROLES = {
    UserRole.BARANGAY_SECRETARY,
    UserRole.BDRRMC_CHAIRPERSON,
    UserRole.BARANGAY_KAGAWAD_TANOD,
    UserRole.MDRRMO_OFFICER,
}
REPORT_SUBMIT_ROLES = REPORT_READ_ROLES - {UserRole.MDRRMO_OFFICER}


class SituationReportPermission(BasePermission):
    """Barangay response staff submit; MDRRMO and response staff read in scope."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or user.role not in REPORT_READ_ROLES:
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.method == 'POST' and user.role in REPORT_SUBMIT_ROLES

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return request.user.role == UserRole.MDRRMO_OFFICER or obj.barangay_id == request.user.barangay_id
        return False

\n