from functools import lru_cache
import ipaddress
from urllib.parse import quote

import requests


def get_client_ip(request):
    """Extract the client IP address, respecting X-Forwarded-For if present."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def get_device_info(request):
    """Keep a concise browser/OS/device summary, not the full fingerprinting UA."""
    if not request:
        return ''
    user_agent = request.META.get('HTTP_USER_AGENT', '').lower()
    if not user_agent:
        return ''

    if any(token in user_agent for token in ('ipad', 'tablet')):
        device_type = 'Tablet'
    elif any(token in user_agent for token in ('mobile', 'iphone', 'android')):
        device_type = 'Mobile'
    else:
        device_type = 'Desktop'

    if 'edg/' in user_agent:
        browser = 'Edge'
    elif 'opr/' in user_agent or 'opera' in user_agent:
        browser = 'Opera'
    elif 'firefox/' in user_agent:
        browser = 'Firefox'
    elif 'chrome/' in user_agent or 'chromium' in user_agent:
        browser = 'Chrome'
    elif 'safari/' in user_agent:
        browser = 'Safari'
    else:
        browser = 'Browser'

    if 'windows' in user_agent:
        operating_system = 'Windows'
    elif 'iphone' in user_agent or 'ipad' in user_agent:
        operating_system = 'iOS'
    elif 'android' in user_agent:
        operating_system = 'Android'
    elif 'mac os' in user_agent or 'macintosh' in user_agent:
        operating_system = 'macOS'
    elif 'linux' in user_agent:
        operating_system = 'Linux'
    else:
        operating_system = 'Unknown OS'

    return f'{device_type} · {browser} on {operating_system}'


@lru_cache(maxsize=2048)
def get_ip_location(ip_address):
    """Return approximate city/region/country; failures never block audit writes."""
    if not ip_address:
        return ''
    try:
        parsed_ip = ipaddress.ip_address(ip_address)
    except ValueError:
        return ''
    if not parsed_ip.is_global:
        return 'Private or local network'

    try:
        response = requests.get(
            f'https://ipwho.is/{quote(str(parsed_ip), safe="")}',
            timeout=(0.8, 1.2),
        )
        response.raise_for_status()
        result = response.json()
    except (requests.RequestException, ValueError):
        return ''
    if not result.get('success'):
        return ''

    parts = [result.get('city'), result.get('region'), result.get('country')]
    return ', '.join(dict.fromkeys(part.strip() for part in parts if isinstance(part, str) and part.strip()))


def get_audit_record_label(table_affected, record_id):
    """Resolve a short human-readable record name for a new audit entry."""
    if not table_affected or not record_id:
        return ''

    from accounts.models import User
    from announcements.models import Announcement, SMSNotification
    from core.models import Disaster, DisasterImpact
    from evacuation_centers.models import EvacuationCenter, EvacuationRecord
    from households.models import Household, HouseholdMember, VulnerabilityIndicator
    from maps.models import HazardMap
    from situation_reports.models import SituationReport

    model_fields = {
        'users': (User, ('username',)),
        'households': (Household, ('household_number', 'head_of_family')),
        'household_members': (HouseholdMember, ('full_name',)),
        'evacuation_centers': (EvacuationCenter, ('name',)),
        'evacuation_records': (EvacuationRecord, ('household__household_number', 'center__name')),
        'disasters': (Disaster, ('name',)),
        'disaster_impacts': (DisasterImpact, ('disaster__name',)),
        'hazard_maps': (HazardMap, ('map_title',)),
        'announcements': (Announcement, ('title',)),
        'sms_notifications': (SMSNotification, ('subject',)),
        'vulnerability_indicators': (VulnerabilityIndicator, ('household__household_number',)),
        'situation_reports': (SituationReport, ('barangay__name', 'disaster__name')),
    }
    definition = model_fields.get(table_affected)
    if not definition:
        return ''
    model, fields = definition
    try:
        record = model.objects.filter(pk=record_id).first()
    except (TypeError, ValueError):
        return ''
    if not record:
        return ''
    values = []
    for field in fields:
        value = record
        for part in field.split('__'):
            value = getattr(value, part, None)
            if value is None:
                break
        if value:
            values.append(str(value).strip())
    return ' · '.join(values)[:255]


def write_audit_log(user, action, table_affected=None, record_id=None, request=None):
    """
    Central helper for writing to AuditLog. Every create/update/archive/
    restore/login action in every module should call this.

    Import is done inside the function (not at module level) to avoid a
    circular import between core and accounts.
    """
    from accounts.models import AuditLog

    client_ip = get_client_ip(request) if request else None
    AuditLog.objects.create(
        user=user,
        action=action,
        table_affected=table_affected,
        record_id=record_id,
        record_label=get_audit_record_label(table_affected, record_id),
        ip_address=client_ip,
        location=get_ip_location(client_ip),
        device_info=get_device_info(request),
    )
