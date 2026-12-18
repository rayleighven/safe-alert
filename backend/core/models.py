import uuid
from django.conf import settings
from django.db import models

from core.choices import StaffRole, DisasterType, DisasterStatus


class TimeStampedModel(models.Model):
    """Abstract base providing created_at / updated_at."""
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ArchivableModel(models.Model):
    """Abstract base providing soft-delete fields."""
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True


class Barangay(models.Model):
    barangay_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    municipality = models.CharField(max_length=100)
    province = models.CharField(max_length=100)
    contact_number = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'barangay'
        verbose_name_plural = 'Barangays'

    def __str__(self):
        return f"{self.name}, {self.municipality}"


class EmergencyContact(TimeStampedModel, ArchivableModel):
    contact_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    barangay = models.ForeignKey(Barangay, on_delete=models.PROTECT, related_name='emergency_contacts')
    name = models.CharField(max_length=100)
    organization = models.CharField(max_length=100, blank=True, null=True)
    role = models.CharField(max_length=50, choices=StaffRole.choices)
    contact_number = models.CharField(max_length=20)
    email = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'emergency_contacts'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=StaffRole.values),
                name='emergency_contacts_role_valid',
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.role})"


class Disaster(models.Model):
    disaster_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    barangay = models.ForeignKey(
        Barangay,
        on_delete=models.PROTECT,
        related_name='disasters',
        null=True,
        blank=True,
        help_text='Null means a municipality-wide disaster managed by the MDRRMO Officer.',
    )
    type = models.CharField(max_length=20, choices=DisasterType.choices)
    name = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=DisasterStatus.choices, default=DisasterStatus.ONGOING)
    declared_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='disasters_resolved',
        null=True,
        blank=True,
    )
    reopened_at = models.DateTimeField(null=True, blank=True)
    reopened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='disasters_reopened',
        null=True,
        blank=True,
    )
    resolution_note = models.TextField(blank=True, default='')
    report_interval_minutes = models.PositiveIntegerField(default=60)

    class Meta:
        db_table = 'disasters'
        constraints = [
            models.CheckConstraint(condition=models.Q(type__in=DisasterType.values), name='disasters_type_valid'),
            models.CheckConstraint(condition=models.Q(status__in=DisasterStatus.values), name='disasters_status_valid'),
            models.CheckConstraint(condition=models.Q(report_interval_minutes__gte=1), name='disasters_report_interval_valid'),
        ]

    def __str__(self):
        return f"{self.name} ({self.status})"


class DisasterImpact(models.Model):
    """Final aggregate impact record retained with a resolved disaster."""

    impact_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    disaster = models.OneToOneField(
        Disaster,
        on_delete=models.PROTECT,
        related_name='impact_record',
    )
    logged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='disaster_impacts_logged',
    )
    logged_at = models.DateTimeField(auto_now=True)
    finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='disaster_impacts_finalized',
        null=True,
        blank=True,
    )
    finalized_at = models.DateTimeField(null=True, blank=True)
    affected_households = models.PositiveIntegerField(null=True, blank=True)
    people_affected = models.PositiveIntegerField(null=True, blank=True)
    people_evacuated = models.PositiveIntegerField(null=True, blank=True)
    injured = models.PositiveIntegerField(null=True, blank=True)
    missing = models.PositiveIntegerField(null=True, blank=True)
    deceased = models.PositiveIntegerField(null=True, blank=True)
    houses_damaged = models.PositiveIntegerField(null=True, blank=True)
    houses_destroyed = models.PositiveIntegerField(null=True, blank=True)
    estimated_damage_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    infrastructure_damage = models.TextField(blank=True)
    agriculture_damage = models.TextField(blank=True)
    other_damage = models.TextField(blank=True)

    class Meta:
        db_table = 'disaster_impacts'
        ordering = ['-logged_at']

    def __str__(self):
        return f'{self.disaster.name} impact record'
