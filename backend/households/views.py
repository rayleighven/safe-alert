# backend/households/views.py
import re
import uuid

from django.db import transaction
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import IsBarangayHealthworker, IsBarangaySecretary
from core.choices import AuditAction, EntryStatus, UserRole
from core.models import Barangay
from core.pagination import StandardResultsSetPagination
from core.utils import write_audit_log
from evacuation_centers.models import EvacuationRecord

from . import rbi_import
from .models import Household, HouseholdMember, VulnerabilityIndicator
from .numbers import next_household_number
from .permissions import HouseholdPermission, VulnerabilityIndicatorPermission
from .serializers import (
    HEALTH_FLAG_FIELDS,
    HouseholdDetailSerializer,
    HouseholdListSerializer,
    HouseholdMemberSerializer,
    VulnerabilityIndicatorSerializer,
)
from .xlsx_reader import SpreadsheetError, read_spreadsheet

BHW_ALLOWED_FIELDS = {'has_senior_citizen', 'has_pwd', 'has_pregnant_member', 'has_child'}


def _submitted_fields(request):
    """The field names a client sent, for field-level write restrictions."""
    data = getattr(request, 'data', None)
    return set(data.keys()) if data is not None else set()


def _reject_flag_input(request, message):
    flagged = _submitted_fields(request) & set(HEALTH_FLAG_FIELDS)
    if flagged:
        raise ValidationError({field: message for field in sorted(flagged)})


HEAD_RELATIONSHIPS = {'head', 'head of family', 'household head', 'head of household'}


def _sync_household_contact(member):
    """The head of the family's number is the household's SMS contact."""
    if (member.relationship or '').strip().lower() not in HEAD_RELATIONSHIPS:
        return
    contact = (member.contact_number or '').strip()
    household = member.household
    if household.contact_number != contact:
        household.contact_number = contact
        household.save(update_fields=['contact_number', 'updated_at'])


def _sync_head_of_family(household):
    """Keep member relationships in step with the household's head of family.

    The household form picks the head from the household's own members (it used
    to be free text), so the member carrying that name becomes the single
    "Head of Family" and the household contact follows their number. Any other
    member still labelled as head is cleared: a relationship is relative to the
    head, so it has to be re-entered by the officer rather than guessed.
    """
    name = (household.head_of_family or '').strip()
    if not name:
        return
    members = list(household.members.filter(is_archived=False))
    head = next(
        (member for member in members if (member.full_name or '').strip().lower() == name.lower()),
        None,
    )
    if head is None:
        return
    for member in members:
        is_head = member.member_id == head.member_id
        relationship = (member.relationship or '').strip().lower()
        if is_head and relationship not in HEAD_RELATIONSHIPS:
            member.relationship = 'Head of Family'
            member.save(update_fields=['relationship', 'updated_at'])
        elif not is_head and relationship in HEAD_RELATIONSHIPS:
            member.relationship = ''
            member.save(update_fields=['relationship', 'updated_at'])
    _sync_household_contact(head)


def _seed_age_flags(member):
    """Senior citizen / child follow from the birth date; PWD and pregnant do not."""
    if not member.age and member.birth_date:
        member.age = HouseholdMember.age_on(member.birth_date)
    derived = {'is_senior_citizen': member.age >= 60, 'is_child': member.age < 18}
    changed = {field: value for field, value in derived.items() if getattr(member, field) != value}
    if changed:
        for field, value in changed.items():
            setattr(member, field, value)
        member.save(update_fields=[*changed, 'updated_at'])


def _purok_sort_key(purok):
    """Sort 'Purok 2' before 'Purok 10' instead of alphabetically."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r'(\d+)', purok or '')]


def _verify_nested_household_access(request, household_pk):
    """
    Nested list endpoints (members/, vulnerability/) filter by household_pk
    from the URL directly — DRF never calls has_object_permission() for list
    actions, so without this check a Resident could read another household's
    data just by changing the UUID in the URL. Explicit check closes that gap.
    """
    household = get_object_or_404(Household, pk=household_pk, is_archived=False)

    if request.user.role == UserRole.RESIDENT:
        if household.resident_user_id != request.user.pk:
            raise PermissionDenied('You do not have access to this household.')
    elif (
        request.user.role != UserRole.MDRRMO_OFFICER
        and household.barangay_id != request.user.barangay_id
    ):
        # Nested list/create routes do not invoke DRF object permissions, so
        # enforce the same barangay boundary explicitly for every role.
        raise PermissionDenied('You do not have access to this household.')
    return household


def _verify_bhw_purok_write(request, household):
    """A BHW may only change health details for households in their purok."""
    if request.user.role != UserRole.BARANGAY_HEALTHWORKER:
        return
    assigned = (request.user.assigned_purok or '').strip().casefold()
    household_purok = (household.purok or '').strip().casefold()
    if not assigned or assigned != household_purok:
        raise PermissionDenied(
            'You can only update households in your assigned purok.'
        )


class HouseholdPagination(StandardResultsSetPagination):
    """Households use the project-wide 50/200 pagination policy."""


class HouseholdViewSet(viewsets.ModelViewSet):
    permission_classes = [HouseholdPermission]
    pagination_class = HouseholdPagination

    def get_permissions(self):
        if self.action in ['archived', 'restore', 'import_rbi', 'resident_candidates']:
            return [IsBarangaySecretary()]
        return super().get_permissions()

    @action(detail=False, methods=['post'], url_path='import-rbi', parser_classes=[MultiPartParser, FormParser])
    def import_rbi(self, request):
        """Read a barangay's RBI workbook and create its households.

        Send ``file`` as multipart form data. The request is a dry run unless
        ``commit`` is true: a dry run parses the workbook and returns exactly
        what would be created (with every row it could not read), so the
        secretary can fix the sheet before anything is written.
        """
        upload = request.FILES.get('file')
        if not upload:
            raise ValidationError({'file': ['Choose the RBI workbook to import.']})
        if upload.size > rbi_import.MAX_FILE_BYTES:
            raise ValidationError({
                'file': [f'The workbook is larger than {rbi_import.MAX_FILE_BYTES // (1024 * 1024)} MB.'],
            })

        commit = str(request.data.get('commit', 'false')).strip().lower() in {'1', 'true', 'yes', 'on'}

        try:
            sheets = read_spreadsheet(upload)
            result = rbi_import.parse_sheets(sheets)
        except SpreadsheetError as error:
            raise ValidationError({'file': [str(error)]})
        except rbi_import.RbiImportError as error:
            raise ValidationError({'file': [str(error)]})

        if not result.households:
            raise ValidationError({
                'file': [
                    'No households could be read from this workbook. It needs a header row with '
                    'columns such as Household No., Last Name, First Name, Age, and Sex.'
                ],
            })

        # Numbering happens before the response so the preview shows the exact
        # household numbers that a commit would create.
        rbi_import.assign_household_numbers(result, request.user.barangay)

        created = None
        if commit:
            created = rbi_import.commit_result(result, request.user, request)

        return Response(
            rbi_import.build_report(result, committed=created),
            status=status.HTTP_201_CREATED if commit and created and created['households'] else status.HTTP_200_OK,
        )

    @action(detail=False, methods=['get'])
    def archived(self, request):
        households = (
            Household.objects.filter(is_archived=True, barangay=request.user.barangay)
            .select_related('barangay', 'resident_user')
            .order_by('household_number')
        )
        serializer = HouseholdListSerializer(households, many=True)
        data = serializer.data
        for record, household in zip(data, households):
            record['archived_at'] = household.archived_at
        return Response(data)

    @action(detail=True, methods=['post'])
    def restore(self, request, pk=None):
        household = get_object_or_404(Household, pk=pk, barangay=request.user.barangay, is_archived=True)
        household.is_archived = False
        household.archived_at = None
        household.save()
        write_audit_log(user=request.user, action=AuditAction.RESTORE, table_affected='households', record_id=household.household_id, request=request)
        return Response(HouseholdDetailSerializer(household).data, status=status.HTTP_200_OK)

    def get_serializer_class(self):
        if self.action == 'list':
            return HouseholdListSerializer
        return HouseholdDetailSerializer

    def get_queryset(self):
        user = self.request.user
        qs = (
            Household.objects.filter(is_archived=False)
            .select_related('barangay', 'resident_user', 'encoded_by')
            .order_by('household_number')
        )
        if user.role == UserRole.MDRRMO_OFFICER:
            # The MDRRMO Officer covers both barangays; the household page asks
            # which barangay to open before listing any records.
            qs = self._scope_to_requested_barangay(qs)
        elif user.role == UserRole.RESIDENT:
            qs = qs.filter(resident_user=user)
        else:
            qs = qs.filter(barangay=user.barangay)
        qs = self._apply_list_filters(qs)
        if self.action not in ('list',):
            # Detail/edit screens render nested members and assessments.
            qs = qs.prefetch_related(
                Prefetch(
                    'members',
                    queryset=HouseholdMember.objects.order_by('created_at'),
                ),
                'vulnerability_indicators',
            )
        return qs

    def _scope_to_requested_barangay(self, qs):
        """Narrow the list to one barangay. Only the MDRRMO Officer gets this choice."""
        requested = self.request.query_params.get('barangay')
        if not requested:
            return qs
        try:
            barangay_id = uuid.UUID(str(requested))
        except (ValueError, AttributeError, TypeError):
            raise ValidationError({'barangay': ['That is not a valid barangay id.']})
        return qs.filter(barangay_id=barangay_id)

    def _apply_list_filters(self, qs):
        """Search and filter options, applied in the database before paging."""
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(household_number__icontains=search)
                | Q(head_of_family__icontains=search)
                | Q(purok__icontains=search)
            )
        priority = self.request.query_params.get('priority')
        if priority in ('High', 'Medium', 'Low'):
            qs = qs.filter(evacuation_priority=priority)
        purok = (self.request.query_params.get('purok') or '').strip()
        if purok:
            qs = qs.filter(purok__iexact=purok)
        return qs

    @action(detail=False, methods=['get'])
    def puroks(self, request):
        """The puroks already in use, for the household form and list dropdowns."""
        qs = Household.objects.filter(is_archived=False)
        if request.user.role != UserRole.MDRRMO_OFFICER:
            qs = qs.filter(barangay=request.user.barangay)
        else:
            # The MDRRMO Officer may ask for one barangay's puroks.
            qs = self._scope_to_requested_barangay(qs)
        puroks = {
            purok.strip()
            for purok in qs.exclude(purok='').values_list('purok', flat=True)
            if purok and purok.strip()
        }
        return Response(sorted(puroks, key=_purok_sort_key))

    @action(detail=False, methods=['get'], url_path='resident-candidates')
    def resident_candidates(self, request):
        """Households that still need a Resident account.

        The Accounts page used to load every household and filter the list in
        the browser, which meant a large barangay downloaded thousands of rows
        and a newly registered household could be missing from a stale list.
        This returns exactly the households a Resident account can be linked
        to, with the head's email (where credentials are sent).
        """
        households = Household.objects.filter(
            barangay=request.user.barangay,
            is_archived=False,
            resident_user__isnull=True,
        ).order_by('household_number').prefetch_related(
            Prefetch(
                'members',
                queryset=HouseholdMember.objects.filter(is_archived=False).order_by('created_at'),
                to_attr='active_members',
            ),
        )

        candidates = []
        for household in households:
            head = next(
                (member for member in household.active_members
                 if (member.relationship or '').strip().lower() in HEAD_RELATIONSHIPS),
                None,
            ) or (household.active_members[0] if household.active_members else None)
            candidates.append({
                'household_id': str(household.household_id),
                'household_number': household.household_number,
                'head_of_family': household.head_of_family,
                'purok': household.purok,
                'head_email': (head.email or '') if head else '',
            })
        return Response(candidates)

    @action(detail=False, methods=['get'], url_path='next-number')
    def next_number(self, request, **kwargs):
        """The household number the next registration would receive.

        Displayed read-only in the form so the Secretary sees the real number
        instead of a placeholder. The number is allocated again at save time
        (under a lock), so this is a preview rather than a reservation.
        """
        return Response({'household_number': next_household_number(request.user.barangay)})

    def perform_create(self, serializer):
        # Household numbers are never typed by hand: the sequence is read and
        # the household inserted while the barangay row is locked, so two
        # secretaries registering at the same moment cannot collide.
        with transaction.atomic():
            Barangay.objects.select_for_update().get(pk=self.request.user.barangay_id)
            instance = serializer.save(
                household_number=next_household_number(self.request.user.barangay),
                encoded_by=self.request.user,
                barangay=self.request.user.barangay,
            )
            _sync_head_of_family(instance)
        write_audit_log(
            user=self.request.user, action=AuditAction.CREATE,
            table_affected='households', record_id=instance.household_id, request=self.request,
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        # The edit form chooses the head from the household's own members, so a
        # changed head has to move the "Head of Family" relationship with it.
        if 'head_of_family' in serializer.validated_data:
            _sync_head_of_family(instance)
        if 'purok' in serializer.validated_data and instance.resident_user_id:
            User.objects.filter(user_id=instance.resident_user_id).update(assigned_purok=instance.purok)
        write_audit_log(
            user=self.request.user, action=AuditAction.UPDATE,
            table_affected='households', record_id=instance.household_id, request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        """Soft delete — archive instead of hard delete, per the schema's is_archived pattern."""
        with transaction.atomic():
            household = Household.objects.select_for_update().get(pk=self.get_object().pk)
            if EvacuationRecord.objects.filter(
                household=household,
                entry_status=EntryStatus.CHECKED_IN,
            ).exists():
                raise ValidationError({
                    'detail': 'This household is currently checked in at an evacuation center. Mark them as departed before archiving.',
                })
            household.is_archived = True
            household.archived_at = timezone.now()
            household.save()
            write_audit_log(
                user=request.user, action=AuditAction.ARCHIVE,
                table_affected='households', record_id=household.household_id, request=request,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class HouseholdMemberViewSet(viewsets.ModelViewSet):
    """Nested under a household: /api/households/{household_pk}/members/

    The Secretary registers members; the Barangay Healthworker is the only role
    that may record the health/sectoral flags (senior citizen, PWD, pregnant,
    child, other), which is what the CART prioritization reads.
    """
    serializer_class = HouseholdMemberSerializer
    permission_classes = [HouseholdPermission]

    def get_permissions(self):
        # A PATCH from the BHW is a health-flag assessment of an existing member;
        # every other write stays with the Secretary (HouseholdPermission).
        if self.request.method in ('PATCH', 'PUT') and self.request.user.role == UserRole.BARANGAY_HEALTHWORKER:
            return [IsBarangayHealthworker()]
        return super().get_permissions()

    def get_queryset(self):
        household = _verify_nested_household_access(self.request, self.kwargs['household_pk'])
        return (
            HouseholdMember.objects.filter(
                household_id=household.household_id, is_archived=False
            )
            .select_related('household')
            .order_by('full_name')
        )

    def perform_create(self, serializer):
        _verify_nested_household_access(self.request, self.kwargs['household_pk'])
        _reject_flag_input(self.request, 'Only the Barangay Healthworker can record health flags.')
        instance = serializer.save(household_id=self.kwargs['household_pk'])
        # The two flags the record itself proves are seeded from the birth date;
        # the rest wait for the BHW's assessment.
        _seed_age_flags(instance)
        _sync_household_contact(instance)
        write_audit_log(
            user=self.request.user, action=AuditAction.CREATE,
            table_affected='household_members', record_id=instance.member_id, request=self.request,
        )

    def perform_update(self, serializer):
        household = _verify_nested_household_access(self.request, self.kwargs['household_pk'])
        _verify_bhw_purok_write(self.request, household)
        if self.request.user.role == UserRole.BARANGAY_HEALTHWORKER:
            disallowed = _submitted_fields(self.request) - set(HEALTH_FLAG_FIELDS)
            if disallowed:
                raise ValidationError({
                    field: 'The Barangay Healthworker may only update health flags.'
                    for field in sorted(disallowed)
                })
        else:
            _reject_flag_input(self.request, 'Only the Barangay Healthworker can record health flags.')
        instance = serializer.save()
        _sync_household_contact(instance)
        write_audit_log(
            user=self.request.user, action=AuditAction.UPDATE,
            table_affected='household_members', record_id=instance.member_id, request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        member = self.get_object()
        member.is_archived = True
        member.archived_at = timezone.now()
        member.save()
        write_audit_log(
            user=request.user, action=AuditAction.ARCHIVE,
            table_affected='household_members', record_id=member.member_id, request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class VulnerabilityIndicatorViewSet(viewsets.ModelViewSet):
    """
    Nested under a household: /api/households/{household_pk}/vulnerability/

    Saving a record (create or update) triggers the CART classifier via a
    post_save signal (see households/signals.py), which recomputes the
    parent Household's evacuation_priority and priority_score automatically.
    """
    serializer_class = VulnerabilityIndicatorSerializer
    permission_classes = [VulnerabilityIndicatorPermission]

    def get_queryset(self):
        _verify_nested_household_access(self.request, self.kwargs['household_pk'])
        return (
            VulnerabilityIndicator.objects.filter(
                household_id=self.kwargs['household_pk'], is_archived=False
            )
            .select_related('household', 'assessed_by')
            .order_by('-assessed_at')
        )

    def _enforce_bhw_field_restriction(self, request):
        if request.user.role == UserRole.BARANGAY_HEALTHWORKER:
            submitted_fields = set(request.data.keys())
            disallowed = submitted_fields - BHW_ALLOWED_FIELDS
            if disallowed:
                raise ValidationError({
                    field: 'Barangay Healthworkers may only edit health-related indicator fields '
                           '(has_senior_citizen, has_pwd, has_pregnant_member, has_child).'
                    for field in disallowed
                })

    def perform_create(self, serializer):
        _verify_nested_household_access(self.request, self.kwargs['household_pk'])
        # BHW can't reach this method anyway (VulnerabilityIndicatorPermission
        # blocks 'create' for BHW at the permission-class level), but the
        # check stays here too as defense in depth.
        self._enforce_bhw_field_restriction(self.request)
        instance = serializer.save(
            household_id=self.kwargs['household_pk'],
            assessed_by=self.request.user,
        )
        write_audit_log(
            user=self.request.user, action=AuditAction.CREATE,
            table_affected='vulnerability_indicators', record_id=instance.indicator_id, request=self.request,
        )

    def perform_update(self, serializer):
        self._enforce_bhw_field_restriction(self.request)
        instance = serializer.save(assessed_by=self.request.user)
        write_audit_log(
            user=self.request.user, action=AuditAction.UPDATE,
            table_affected='vulnerability_indicators', record_id=instance.indicator_id, request=self.request,
        )
