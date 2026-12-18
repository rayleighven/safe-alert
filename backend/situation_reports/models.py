import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import Barangay, Disaster


class SituationReport(models.Model):
    """An append-only, aggregate barangay update for an ongoing disaster."""

    class RoadAccess(models.TextChoices):
        UNKNOWN = 'Unknown', 'Unknown'
        PASSABLE = 'Passable', 'Passable'
        RESTRICTED = 'Restricted', 'Restricted'
        BLOCKED = 'Blocked', 'Blocked'

    class UtilityStatus(models.TextChoices):
        UNKNOWN = 'Unknown', 'Unknown'
        AVAILABLE = 'Available', 'Available'
        DISRUPTED = 'Disrupted', 'Disrupted'

    report_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    disaster = models.ForeignKey(
        Disaster,
        on_delete=models.PROTECT,
        related_name='situation_reports',
    )
    barangay = models.ForeignKey(
        Barangay,
        on_delete=models.PROTECT,
        related_name='situation_reports',
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='situation_reports_submitted',
    )
    as_of = models.DateTimeField(default=timezone.now)
    submitted_at = models.DateTimeField(auto_now_add=True)
    correction_reason = models.TextField(null=True, blank=True)

    # Null means the barangay has not confirmed the count; zero means confirmed none.
    affected_households = models.PositiveIntegerField(null=True, blank=True)
    people_affected = models.PositiveIntegerField(null=True, blank=True)
    people_evacuated = models.PositiveIntegerField(null=True, blank=True)
    injured = models.PositiveIntegerField(null=True, blank=True)
    missing = models.PositiveIntegerField(null=True, blank=True)
    deceased = models.PositiveIntegerField(null=True, blank=True)

    road_access = models.CharField(
        max_length=16,
        choices=RoadAccess.choices,
        default=RoadAccess.UNKNOWN,
    )
    water_status = models.CharField(
        max_length=16,
        choices=UtilityStatus.choices,
        default=UtilityStatus.UNKNOWN,
    )
    power_status = models.CharField(
        max_length=16,
        choices=UtilityStatus.choices,
        default=UtilityStatus.UNKNOWN,
    )
    communications_status = models.CharField(
        max_length=16,
        choices=UtilityStatus.choices,
        default=UtilityStatus.UNKNOWN,
    )
    urgent_needs = models.TextField(blank=True)
    situation_summary = models.TextField(blank=True)

    class Meta:
        db_table = 'situation_reports'
        ordering = ['-as_of', '-submitted_at']
        indexes = [
            models.Index(
                fields=['disaster', 'barangay', '-as_of', '-submitted_at'],
                name='sitrep_dsb_asof_idx',
            ),
        ]

    def __str__(self):
        return f'{self.barangay.name} situation report ({self.as_of:%Y-%m-%d %H:%M})'


