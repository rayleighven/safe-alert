import uuid
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from core.choices import UserRole, UserStatus, AuditAction
from core.models import Barangay


class UserManager(DjangoUserManager):
    """
    Extends Django's default UserManager so `python manage.py createsuperuser`
    (which only ever prompts for username/email/password) doesn't try to save
    role='' — which would fail the users_role_valid CHECK constraint. Regular
    account creation through the API always sets role/status explicitly via
    UserAdminSerializer, so this only affects the createsuperuser path.
    """
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', UserRole.BARANGAY_SECRETARY)
        extra_fields.setdefault('status', UserStatus.ACTIVE)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    user_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    avatar = models.ImageField(upload_to='profile_avatars/', blank=True, null=True)
    role = models.CharField(max_length=30, choices=UserRole.choices)
    barangay = models.ForeignKey(
        Barangay,
        on_delete=models.PROTECT,
        related_name='users',
        null=True,
        blank=True,  # nullable: MDRRMO Officer is municipal-level, not tied to one barangay
    )
    status = models.CharField(max_length=20, choices=UserStatus.choices, default=UserStatus.ACTIVE)
    must_change_password = models.BooleanField(
        default=False,
        help_text='True while the account still uses an administrator-generated temporary password.',
    )
    assigned_purok = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text='Purok associated with this account. For Residents this matches their household; '
                   'for Barangay Healthworkers it identifies their assigned area.',
    )
    contact_number = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        help_text='Mobile number for this account. Evacuation centers use it when this account '
                   'is chosen as the center\'s contact person.',
    )
    username_changed_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text='When the owner last changed their username (allowed once every 30 days).',
    )

    # Required overrides so this custom user model doesn't clash with
    # Django's default auth.User reverse accessors for groups/permissions.
    groups = models.ManyToManyField(Group, related_name='safealert_user_set', blank=True)
    user_permissions = models.ManyToManyField(Permission, related_name='safealert_user_set', blank=True)

    objects = UserManager()

    class Meta:
        db_table = 'users'
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=UserRole.values), name='users_role_valid'),
            models.CheckConstraint(condition=models.Q(status__in=UserStatus.values), name='users_status_valid'),
        ]
        indexes = [
            models.Index(fields=['barangay', 'status'], name='user_bar_status_idx'),
            models.Index(fields=['role', 'status'], name='user_role_status_idx'),
        ]

    def __str__(self):
        return f"{self.username} ({self.role})"

    def save(self, *args, **kwargs):
        """Keep Django's `is_active` flag in lock-step with `status`.

        `status` is the account-administration source of truth (the UI edits
        it), while Django's authentication backend and `createsuperuser`/admin
        read `is_active`. Synchronising here covers every write path (API,
        admin, shell), not just the serializer. `update_fields` is extended so
        a targeted `save(update_fields=['status'])` also persists the flag.
        """
        expected_is_active = self.status == UserStatus.ACTIVE
        if self.is_active != expected_is_active:
            self.is_active = expected_is_active
            update_fields = kwargs.get('update_fields')
            if update_fields is not None:
                kwargs['update_fields'] = set(update_fields) | {'is_active'}
        return super().save(*args, **kwargs)


class UserAddress(models.Model):
    address_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    street = models.CharField(max_length=150)
    sitio = models.CharField(max_length=100, blank=True, null=True)
    barangay = models.CharField(max_length=100)  # free-text per schema, not FK to core.Barangay
    municipality = models.CharField(max_length=100)
    province = models.CharField(max_length=100)
    address_type = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        db_table = 'user_addresses'

    def __str__(self):
        return f"{self.street}, {self.barangay} ({self.address_type or 'N/A'})"


class PasswordResetCode(models.Model):
    """A single-use, hashed OTP for password recovery."""
    reset_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_codes')
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'password_reset_codes'
        indexes = [models.Index(fields=['user', 'used_at', 'expires_at'])]


class AuditLog(models.Model):
    """
    Lives in accounts (not core) because it FKs to User, while User itself
    FKs to core.Barangay — putting AuditLog in core would create a circular
    app dependency (core -> accounts -> core).
    """
    audit_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='audit_logs', null=True, blank=True)
    action = models.CharField(max_length=20, choices=AuditAction.choices)
    table_affected = models.CharField(max_length=100, blank=True, null=True)
    record_id = models.UUIDField(null=True, blank=True)
    record_label = models.CharField(max_length=255, blank=True, default='')
    ip_address = models.CharField(max_length=45, blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, default='')
    device_info = models.CharField(max_length=255, blank=True, default='')
    performed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'audit_logs'
        constraints = [
            models.CheckConstraint(condition=models.Q(action__in=AuditAction.values), name='audit_logs_action_valid'),
        ]
        ordering = ['-performed_at']
        indexes = [
            models.Index(fields=['user', '-performed_at'], name='audit_user_time_idx'),
            models.Index(fields=['table_affected', '-performed_at'], name='audit_table_time_idx'),
        ]

    def __str__(self):
        return f"{self.user or 'Unknown'} - {self.action} @ {self.performed_at}"
