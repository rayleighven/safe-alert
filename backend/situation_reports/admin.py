from django.contrib import admin

from .models import SituationReport


@admin.register(SituationReport)
class SituationReportAdmin(admin.ModelAdmin):
    list_display = ('barangay', 'disaster', 'submitted_at', 'submitted_by')
    list_filter = ('disaster', 'barangay', 'road_access', 'submitted_at')
    search_fields = ('barangay__name', 'disaster__name', 'situation_summary', 'urgent_needs')
    readonly_fields = ('report_id', 'submitted_at', 'submitted_by')

\n