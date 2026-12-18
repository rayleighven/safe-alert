from datetime import date, timedelta
from unittest.mock import patch

from axes.models import AccessAttempt
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from core.choices import AuditAction, UserRole, UserStatus
from core.models import Barangay

from .models import AuditLog, PasswordResetCode, User
from .serializers import UserAdminSerializer


@override_settings(
    AXES_ENABLED=True,
    AXES_FAILURE_LIMIT=3,
    AXES_COOLOFF_TIME=timedelta(minutes=1),
    AXES_LOCKOUT_PARAMETERS=[['username', 'ip_address']],
    AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT=False,
)
class LoginLockoutTests(TestCase):
    """Regression coverage for accounts created through UserAdminSerializer."""

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion',
            municipality='Test Municipality',
            province='Test Province',
            contact_number='09171234567',
        )
        serializer = UserAdminSerializer(data={
            'username': 'bhw_lockout_test',
            'email': 'bhw-lockout@example.com',
            'role': UserRole.BARANGAY_HEALTHWORKER,
            'barangay': self.barangay.name,
            'assigned_purok': 'Purok 1',
            'status': UserStatus.ACTIVE,
            'contact_number': '09171234567',
            'credential_delivery': 'screen',
        })
        serializer.is_valid(raise_exception=True)
        self.user = serializer.save()
        self.password = serializer.generated_password
        self.login_url = reverse('login')
        self.client_ip = '198.51.100.10'

    def login(self, username, password):
        return self.client.post(
            self.login_url,
            {'username': username, 'password': password},
            REMOTE_ADDR=self.client_ip,
        )

    def assert_lockout_and_recovery(self, user, password):
        for _ in range(3):
            self.login(user.username, 'not-the-password')

        attempt = AccessAttempt.objects.get(
            username=user.username,
            ip_address=self.client_ip,
        )
        self.assertEqual(attempt.failures_since_start, 3)

        locked_response = self.login(user.username, 'not-the-password')
        self.assertEqual(locked_response.status_code, 403)
        self.assertEqual(
            locked_response.json(),
            {'detail': 'Maximum attempts tried. Try again in 1 minute.'},
        )

        attempt.attempt_time = timezone.now() - timedelta(seconds=61)
        attempt.save(update_fields=['attempt_time'])

        recovered_response = self.login(user.username, password)
        self.assertEqual(recovered_response.status_code, 200)

    def test_created_user_is_locked_after_three_failures_and_recovers_after_cooloff(self):
        self.assert_lockout_and_recovery(
            self.user,
            self.password,
        )

    def test_superuser_has_the_same_lockout_and_recovery_behavior(self):
        superuser = self.user.__class__.objects.create_superuser(
            username='admin_lockout_test',
            password='Correct-Horse-Battery-Staple-456!',
        )
        self.assert_lockout_and_recovery(
            superuser,
            'Correct-Horse-Battery-Staple-456!',
        )

    def test_login_rejects_a_barangay_that_does_not_match_the_account(self):
        response = self.client.post(self.login_url, {
            'username': self.user.username,
            'password': self.password,
            'access_area': 'Cambanac',
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('access_area', response.json())

    @override_settings(TRUSTED_PROXY_COUNT=0)
    def test_spoofed_xff_header_cannot_bypass_lockout_without_trusted_proxies(self):
        for _ in range(3):
            self.login(self.user.username, 'not-the-password')

        spoofed = self.client.post(
            self.login_url,
            {'username': self.user.username, 'password': self.password},
            REMOTE_ADDR=self.client_ip,
            HTTP_X_FORWARDED_FOR='203.0.113.77',
        )
        self.assertEqual(spoofed.status_code, 403)

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_proxy_mode_uses_rightmost_ip_and_does_not_lock_other_clients(self):
        proxy_addr = '10.0.0.1'
        for idx in range(3):
            # Even with a spoofed leftmost header, the proxy-appended IP is the rightmost entry.
            self.client.post(
                self.login_url,
                {'username': self.user.username, 'password': 'not-the-password'},
                REMOTE_ADDR=proxy_addr,
                HTTP_X_FORWARDED_FOR=f'9.9.9.{idx}, 198.51.100.20',
            )

        attacker_blocked = self.client.post(
            self.login_url,
            {'username': self.user.username, 'password': self.password},
            REMOTE_ADDR=proxy_addr,
            HTTP_X_FORWARDED_FOR='8.8.8.8, 198.51.100.20',
        )
        self.assertEqual(attacker_blocked.status_code, 403)

        # A different user IP behind the same reverse proxy is not locked out.
        other_client = self.client.post(
            self.login_url,
            {'username': self.user.username, 'password': self.password},
            REMOTE_ADDR=proxy_addr,
            HTTP_X_FORWARDED_FOR='198.51.100.21',
        )
        self.assertEqual(other_client.status_code, 200)

    def test_failed_logins_and_lockouts_are_written_to_audit_log(self):
        for _ in range(2):
            self.login(self.user.username, 'not-the-password')
        self.assertEqual(
            AuditLog.objects.filter(user=self.user, action=AuditAction.LOGIN_FAILED).count(),
            2,
        )

        # 3rd failure triggers axes lockout; 4th hits _is_locked_out.
        self.login(self.user.username, 'not-the-password')
        self.login(self.user.username, 'not-the-password')
        self.assertGreaterEqual(
            AuditLog.objects.filter(user=self.user, action=AuditAction.LOCKOUT).count(),
            1,
        )

        self.login('ghost_unknown_user', 'not-the-password')
        self.assertTrue(
            AuditLog.objects.filter(
                user__isnull=True,
                action=AuditAction.LOGIN_FAILED,
                record_label='Unknown user: ghost_unknown_user',
            ).exists()
        )


class BarangayAccountScopeTests(TestCase):
    def setUp(self):
        self.cambanac = Barangay.objects.create(name='Cambanac', municipality='Baclayon', province='Bohol', contact_number='09171234567')
        self.poblacion = Barangay.objects.create(name='Poblacion', municipality='Baclayon', province='Bohol', contact_number='09171234568')
        self.secretary = self.create_user('cambanac_secretary', UserRole.BARANGAY_SECRETARY, self.cambanac)
        self.local_user = self.create_user('cambanac_bhw', UserRole.BARANGAY_HEALTHWORKER, self.cambanac)
        self.remote_user = self.create_user('poblacion_bhw', UserRole.BARANGAY_HEALTHWORKER, self.poblacion)
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    @staticmethod
    def create_user(username, role, barangay):
        return User.objects.create_user(
            username=username,
            password='Correct-Horse-Battery-Staple-123!',
            role=role,
            barangay=barangay,
            status=UserStatus.ACTIVE,
        )

    def test_secretary_only_receives_accounts_from_own_barangay(self):
        response = self.client.get(reverse('user-admin-list'))
        self.assertEqual(response.status_code, 200)
        usernames = {account['username'] for account in response.json()['results']}
        self.assertEqual(usernames, {'cambanac_secretary', 'cambanac_bhw'})

    def test_secretary_cannot_retrieve_another_barangays_account(self):
        response = self.client.get(reverse('user-admin-detail', args=[self.remote_user.user_id]))
        self.assertEqual(response.status_code, 404)

    def test_secretary_cannot_create_an_account_for_another_barangay(self):
        response = self.client.post(reverse('user-admin-list'), {
            'username': 'not_allowed',
            'email': 'not-allowed@example.com',
            'role': UserRole.BARANGAY_HEALTHWORKER,
            'barangay': self.poblacion.name,
            'assigned_purok': 'Purok 1',
            'status': UserStatus.ACTIVE,
            'credential_delivery': 'screen',
        })
        self.assertEqual(response.status_code, 400)

    def test_secretary_can_create_an_account_in_own_barangay(self):
        response = self.client.post(reverse('user-admin-list'), {
            'username': 'new_cambanac_tanod',
            'email': 'new-tanod@example.com',
            'role': UserRole.BARANGAY_KAGAWAD_TANOD,
            'assigned_purok': 'Purok 2',
            'status': UserStatus.ACTIVE,
            'contact_number': '09171234567',
            'credential_delivery': 'screen',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['barangay'], self.cambanac.name)
        self.assertEqual(response.json()['assigned_purok'], 'Purok 2')

    def test_secretary_can_change_a_local_accounts_status(self):
        response = self.client.patch(
            reverse('user-admin-detail', args=[self.local_user.user_id]),
            {'status': UserStatus.INACTIVE},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.local_user.refresh_from_db()
        self.assertEqual(self.local_user.status, UserStatus.INACTIVE)


class DuplicateEmailValidationTests(TestCase):
    """
    Regression coverage for enforcing email uniqueness on account creation
    and update via UserAdminSerializer (previously unenforced).
    """

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion',
            municipality='Baclayon',
            province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='email_test_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.existing_user = User.objects.create_user(
            username='email_test_existing',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_HEALTHWORKER,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
            email='taken@example.com',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def test_create_rejects_duplicate_email(self):
        response = self.client.post(reverse('user-admin-list'), {
            'username': 'email_test_new',
            'role': UserRole.BARANGAY_KAGAWAD_TANOD,
            'status': UserStatus.ACTIVE,
            'email': 'taken@example.com',
            'credential_delivery': 'screen',
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.json())

    def test_create_rejects_duplicate_email_case_insensitively(self):
        response = self.client.post(reverse('user-admin-list'), {
            'username': 'email_test_new_2',
            'role': UserRole.BARANGAY_KAGAWAD_TANOD,
            'status': UserStatus.ACTIVE,
            'email': 'TAKEN@EXAMPLE.COM',
            'credential_delivery': 'screen',
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.json())

    def test_create_allows_unique_email(self):
        response = self.client.post(reverse('user-admin-list'), {
            'username': 'email_test_new_3',
            'role': UserRole.BARANGAY_KAGAWAD_TANOD,
            'assigned_purok': 'Purok 1',
            'status': UserStatus.ACTIVE,
            'email': 'unique@example.com',
            'contact_number': '09171234567',
            'credential_delivery': 'screen',
        })
        self.assertEqual(response.status_code, 201)

    def test_update_allows_keeping_own_email(self):
        response = self.client.patch(
            reverse('user-admin-detail', args=[self.existing_user.user_id]),
            {'email': 'taken@example.com'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)

    def test_blank_email_is_rejected_as_required_not_as_duplicate(self):
        User.objects.create_user(
            username='email_test_blank_1',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
            email='',
        )
        response = self.client.post(reverse('user-admin-list'), {
            'username': 'email_test_blank_2',
            'role': UserRole.BARANGAY_KAGAWAD_TANOD,
            'status': UserStatus.ACTIVE,
            'email': '',
            'credential_delivery': 'screen',
        })
        # An existing blank email must not be reported as a duplicate; a blank
        # email is still rejected because every new account needs a delivery
        # address.
        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.json())
        self.assertNotIn('already in use', str(response.json()))


class GeneratedCredentialDeliveryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Credential Test Barangay', municipality='Baclayon', province='Bohol', contact_number='09171234561',
        )
        self.secretary = User.objects.create_user(
            username='credential_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def account_data(self, **overrides):
        data = {
            'username': 'generated_credential_user',
            'email': 'recipient@example.com',
            'role': UserRole.BARANGAY_HEALTHWORKER,
            'assigned_purok': 'Purok 1',
            'status': UserStatus.ACTIVE,
            'contact_number': '09171234567',
            'credential_delivery': 'screen',
        }
        data.update(overrides)
        return data

    def test_screen_delivery_returns_generated_password_only_in_create_response(self):
        response = self.client.post(reverse('user-admin-list'), self.account_data())

        self.assertEqual(response.status_code, 201)
        password = response.json()['temporary_password']
        self.assertGreaterEqual(len(password), 18)
        user = User.objects.get(username='generated_credential_user')
        self.assertTrue(user.check_password(password))
        detail_response = self.client.get(reverse('user-admin-detail', args=[user.user_id]))
        self.assertNotIn('temporary_password', detail_response.json())

    def test_all_account_creation_requires_an_email_address(self):
        response = self.client.post(reverse('user-admin-list'), self.account_data(email=''))

        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.json())

    @override_settings(
        EMAIL_DRY_RUN=False,
        EMAIL_HOST='mail.example.test',
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        DEFAULT_FROM_EMAIL='SAFE-ALERT <no-reply@example.test>',
    )
    def test_email_delivery_sends_credentials_without_returning_password(self):
        response = self.client.post(reverse('user-admin-list'), self.account_data(credential_delivery='email'))

        self.assertEqual(response.status_code, 201)
        self.assertNotIn('temporary_password', response.json())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['recipient@example.com'])
        self.assertIn('Username: generated_credential_user', mail.outbox[0].body)
        self.assertIn('Temporary password:', mail.outbox[0].body)

        # Same dark, logo-branded design as the reset code email.
        message = mail.outbox[0]
        self.assertEqual(message.alternatives[0][1], 'text/html')
        html = message.alternatives[0][0]
        self.assertIn('generated_credential_user', html)
        self.assertIn('Temporary password', html)
        self.assertIn('cid:safe-alert-logo', html)
        self.assertTrue(
            any(part.get('Content-ID') == '<safe-alert-logo>' for part in message.attachments),
        )

    @override_settings(EMAIL_DRY_RUN=True)
    def test_email_delivery_does_not_create_account_when_smtp_is_not_live(self):
        response = self.client.post(reverse('user-admin-list'), self.account_data(credential_delivery='email'))

        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username='generated_credential_user').exists())


class GeneratedUsernameTests(TestCase):
    """Usernames are generated: residents from the household number, staff from the name."""

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Username Test Barangay', municipality='Baclayon', province='Bohol', contact_number='09171234563',
        )
        self.secretary = User.objects.create_user(
            username='username_test_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def staff_payload(self, **overrides):
        data = {
            'email': 'new-staff@example.com',
            'first_name': 'Rosa',
            'last_name': 'Delacruz',
            'role': UserRole.BARANGAY_HEALTHWORKER,
            'assigned_purok': 'Purok 1',
            'status': UserStatus.ACTIVE,
            'contact_number': '09171234567',
            'credential_delivery': 'screen',
        }
        data.update(overrides)
        return data

    def test_staff_account_without_username_gets_a_name_based_username(self):
        response = self.client.post(reverse('user-admin-list'), self.staff_payload())

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['username'], 'rdelacruz')
        self.assertTrue(response.json()['must_change_password'])

    def test_staff_username_suggestion_avoids_collisions(self):
        User.objects.create_user(
            username='rdelacruz', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_HEALTHWORKER, barangay=self.barangay, status=UserStatus.ACTIVE,
        )

        response = self.client.post(reverse('user-admin-list'), self.staff_payload())

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['username'], 'rdelacruz-2')

    def test_resident_username_is_generated_from_the_household_number(self):
        from households.models import Household, HouseholdMember

        household = Household.objects.create(
            barangay=self.barangay,
            household_number='HH-000042',
            head_of_family='Test Family',
            contact_number='09170000000',
            address='Test Address, Purok 1',
            purok='Purok 1',
            total_members=2,
            encoded_by=self.secretary,
        )
        # The resident account takes its email from the head of the family.
        HouseholdMember.objects.create(
            household=household, full_name='Test Family Head', email='head-42@example.com',
            birth_date=date(1980, 1, 1), age=46, sex='Male', relationship='Head of Family',
        )

        response = self.client.post(reverse('user-admin-create-resident'), {
            'household_id': str(household.household_id),
            'credential_delivery': 'screen',
        })

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['username'], 'hh-000042')
        self.assertEqual(response.json()['email'], 'head-42@example.com')
        self.assertTrue(response.json()['must_change_password'])
        user = User.objects.get(username='hh-000042')
        self.assertTrue(user.check_password(response.json()['temporary_password']))
        household.refresh_from_db()
        self.assertEqual(household.resident_user_id, user.user_id)


class FirstLoginPasswordChangeTests(TestCase):
    """A generated temporary password can't be used for anything else."""

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='First Login Barangay', municipality='Baclayon', province='Bohol', contact_number='09171234564',
        )
        self.secretary = User.objects.create_user(
            username='first_login_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def test_temporary_password_must_be_replaced_before_other_endpoints(self):
        created = self.client.post(reverse('user-admin-list'), {
            'email': 'first-login@example.com',
            'first_name': 'Rosa',
            'last_name': 'Delacruz',
            'role': UserRole.BARANGAY_HEALTHWORKER,
            'assigned_purok': 'Purok 1',
            'status': UserStatus.ACTIVE,
            'contact_number': '09171234567',
            'credential_delivery': 'screen',
        })
        self.assertEqual(created.status_code, 201)
        username = created.json()['username']
        temporary_password = created.json()['temporary_password']

        anonymous = APIClient()
        login = anonymous.post(reverse('login'), {'username': username, 'password': temporary_password})
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.json()['user']['must_change_password'])
        access = login.json()['access']

        blocked = anonymous.get('/api/households/', HTTP_AUTHORIZATION=f'Bearer {access}')
        self.assertEqual(blocked.status_code, 403)
        self.assertIn('new password', blocked.json()['detail'])

        changed = anonymous.post(reverse('change-password'), {
            'current_password': temporary_password,
            'new_password': 'Brand-New-Password-456!',
            'confirm_password': 'Brand-New-Password-456!',
        }, format='json', HTTP_AUTHORIZATION=f'Bearer {access}')
        self.assertEqual(changed.status_code, 200)
        self.assertFalse(User.objects.get(username=username).must_change_password)

        relogin = anonymous.post(reverse('login'), {'username': username, 'password': 'Brand-New-Password-456!'})
        self.assertEqual(relogin.status_code, 200)
        allowed = anonymous.get(
            '/api/households/',
            HTTP_AUTHORIZATION=f"Bearer {relogin.json()['access']}",
        )
        self.assertEqual(allowed.status_code, 200)


@override_settings(
    EMAIL_DRY_RUN=False,
    EMAIL_HOST='mail.example.test',
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    DEFAULT_FROM_EMAIL='SAFE-ALERT <no-reply@example.test>',
    PASSWORD_RESET_OTP_TTL_MINUTES=10,
    PASSWORD_RESET_OTP_MAX_ATTEMPTS=5,
)
@override_settings(
    EMAIL_DRY_RUN=False,
    EMAIL_HOST='mail.example.test',
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class PasswordResetTests(TestCase):
    def setUp(self):
        barangay = Barangay.objects.create(
            name='Password Reset Barangay', municipality='Baclayon', province='Bohol', contact_number='09171234562',
        )
        self.user = User.objects.create_user(
            username='password_reset_user', email='reset@example.com', password='Old-Correct-Password-123!',
            role=UserRole.BARANGAY_HEALTHWORKER, barangay=barangay, status=UserStatus.ACTIVE,
        )

    @patch('accounts.views.secrets.randbelow', return_value=123456)
    def test_request_sends_otp_and_confirm_changes_password(self, _mock_randbelow):
        request_response = self.client.post(reverse('password-reset-request'), {'email': self.user.email})

        self.assertEqual(request_response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('123456', mail.outbox[0].body)
        self.assertEqual(PasswordResetCode.objects.filter(user=self.user, used_at__isnull=True).count(), 1)

        # The HTML version carries the same code, the safety section, and the
        # SAFE-ALERT logo as an inline (CID) attachment.
        message = mail.outbox[0]
        self.assertEqual(message.alternatives[0][1], 'text/html')
        html = message.alternatives[0][0]
        self.assertIn('123456', html)
        self.assertIn('cid:safe-alert-logo', html)
        self.assertIn("If this wasn", html)
        self.assertTrue(
            any(part.get('Content-ID') == '<safe-alert-logo>' for part in message.attachments),
            'the logo must travel with the message as an inline image',
        )

        confirm_response = self.client.post(reverse('password-reset-confirm'), {
            'email': self.user.email,
            'otp': '123456',
            'new_password': 'New-Correct-Password-456!',
            'confirm_password': 'New-Correct-Password-456!',
        })

        self.assertEqual(confirm_response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('New-Correct-Password-456!'))
        self.assertFalse(PasswordResetCode.objects.filter(user=self.user, used_at__isnull=True).exists())

    def test_request_rejects_an_email_with_no_account(self):
        response = self.client.post(reverse('password-reset-request'), {'email': 'nobody@example.com'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.json())
        self.assertIn('No SAFE-ALERT account', ' '.join(response.json()['email']))
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(PasswordResetCode.objects.exists())

    def test_request_rejects_an_inactive_account(self):
        self.user.status = UserStatus.INACTIVE
        self.user.is_active = False
        self.user.save(update_fields=['status', 'is_active'])

        response = self.client.post(reverse('password-reset-request'), {'email': self.user.email})

        self.assertEqual(response.status_code, 400)
        self.assertIn('not active', ' '.join(response.json()['email']))
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_otp_does_not_change_password(self):
        PasswordResetCode.objects.create(
            user=self.user,
            code_hash='pbkdf2_sha256$600000$invalid$invalid',
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        response = self.client.post(reverse('password-reset-confirm'), {
            'email': self.user.email,
            'otp': '000000',
            'new_password': 'New-Correct-Password-456!',
            'confirm_password': 'New-Correct-Password-456!',
        })

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Old-Correct-Password-123!'))


class PasswordChangeSecurityTests(TestCase):
    def setUp(self):
        barangay = Barangay.objects.create(
            name='Password Test Barangay',
            municipality='Baclayon',
            province='Bohol',
            contact_number='09171234569',
        )
        self.user = User.objects.create_user(
            username='password_security_test',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_HEALTHWORKER,
            barangay=barangay,
            status=UserStatus.ACTIVE,
        )
        self.refresh_token = RefreshToken.for_user(self.user)
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_password_change_revokes_all_outstanding_refresh_tokens(self):
        response = self.client.post(
            reverse('change-password'),
            {
                'current_password': 'Correct-Horse-Battery-Staple-123!',
                'new_password': 'New-Correct-Horse-Battery-Staple-456!',
                'confirm_password': 'New-Correct-Horse-Battery-Staple-456!',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['reauthentication_required'])
        self.assertTrue(
            BlacklistedToken.objects.filter(token__jti=self.refresh_token['jti']).exists()
        )

    def test_password_change_rejects_mismatched_confirmation(self):
        response = self.client.post(
            reverse('change-password'),
            {
                'current_password': 'Correct-Horse-Battery-Staple-123!',
                'new_password': 'New-Correct-Horse-Battery-Staple-456!',
                'confirm_password': 'Different-Password-789!',
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('confirm_password', response.json())
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Correct-Horse-Battery-Staple-123!'))

    def test_password_change_requires_confirmation_field(self):
        response = self.client.post(
            reverse('change-password'),
            {
                'current_password': 'Correct-Horse-Battery-Staple-123!',
                'new_password': 'New-Correct-Horse-Battery-Staple-456!',
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('confirm_password', response.json())

    def test_password_change_accepts_ten_character_password(self):
        response = self.client.post(
            reverse('change-password'),
            {
                'current_password': 'Correct-Horse-Battery-Staple-123!',
                'new_password': 'Ab1!xyZw90',
                'confirm_password': 'Ab1!xyZw90',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Ab1!xyZw90'))

    def test_password_change_rejects_password_shorter_than_ten_characters(self):
        response = self.client.post(
            reverse('change-password'),
            {
                'current_password': 'Correct-Horse-Battery-Staple-123!',
                'new_password': 'Ab1!xyZw9',
                'confirm_password': 'Ab1!xyZw9',
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('new_password', response.json())
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Correct-Horse-Battery-Staple-123!'))


class ProfileNameValidationTests(TestCase):
    """First and last name are letters only, and never blank — for every role.

    The profile form is the same for every role, so the rule lives in the
    profile serializer itself rather than in one screen.
    """

    ROLES = [
        UserRole.BARANGAY_SECRETARY,
        UserRole.BDRRMC_CHAIRPERSON,
        UserRole.BARANGAY_KAGAWAD_TANOD,
        UserRole.BARANGAY_HEALTHWORKER,
        UserRole.MDRRMO_OFFICER,
        UserRole.RESIDENT,
    ]

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion',
            municipality='Baclayon',
            province='Bohol',
            contact_number='09171234567',
        )
        self.client = APIClient()

    def _user(self, role, index):
        return User.objects.create_user(
            username=f'name_validation_{index}',
            password='Correct-Horse-Battery-Staple-123!',
            first_name='Juan',
            last_name='Dela Cruz',
            role=role,
            barangay=None if role == UserRole.MDRRMO_OFFICER else self.barangay,
            status=UserStatus.ACTIVE,
        )

    def _patch(self, user, payload):
        self.client.force_authenticate(user)
        return self.client.patch(reverse('profile'), payload, format='json')

    def test_empty_names_are_rejected_for_every_role(self):
        for index, role in enumerate(self.ROLES):
            user = self._user(role, index)
            for field in ('first_name', 'last_name'):
                with self.subTest(role=role, field=field):
                    response = self._patch(user, {field: ''})
                    self.assertEqual(response.status_code, 400)
                    self.assertIn(field, response.json())

    def test_whitespace_only_names_are_rejected(self):
        user = self._user(UserRole.BARANGAY_SECRETARY, 0)

        response = self._patch(user, {'first_name': '   ', 'last_name': 'Dela Cruz'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('first_name', response.json())

    def test_names_with_digits_are_rejected(self):
        user = self._user(UserRole.BARANGAY_SECRETARY, 0)
        for value in ('Juan1', '123', 'Juan 2nd', 'D3la Cruz'):
            with self.subTest(value=value):
                response = self._patch(user, {'first_name': value})
                self.assertEqual(response.status_code, 400)
                self.assertIn('first_name', response.json())

    def test_symbols_that_are_not_part_of_a_name_are_rejected(self):
        user = self._user(UserRole.BARANGAY_SECRETARY, 0)

        response = self._patch(user, {'last_name': 'Dela@Cruz'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('last_name', response.json())

    def test_a_real_name_is_accepted_and_trimmed(self):
        user = self._user(UserRole.RESIDENT, 0)

        response = self._patch(user, {'first_name': '  Ma. Corazón  ', 'last_name': "O'Brien-Peña", 'contact_number': '09171234567'})

        self.assertEqual(response.status_code, 200, response.json())
        user.refresh_from_db()
        self.assertEqual(user.first_name, 'Ma. Corazón')
        self.assertEqual(user.last_name, "O'Brien-Peña")

    def test_troll_names_made_of_punctuation_or_repeated_marks_are_rejected(self):
        user = self._user(UserRole.BARANGAY_SECRETARY, 0)
        values = (
            '...', '---', "'''", '.. ..', '.John', 'John-', "John'",
            'John....Paul', 'John--Paul', "O''Brien", 'John  Paul', 'A...B',
            'A.A.A.',
        )
        for value in values:
            with self.subTest(value=value):
                response = self._patch(user, {'first_name': value})
                self.assertEqual(response.status_code, 400)
                self.assertIn('first_name', response.json())

    def test_compound_names_with_single_separators_are_still_accepted(self):
        user = self._user(UserRole.RESIDENT, 0)

        response = self._patch(
            user,
            {
                'first_name': 'Ma. Teresa',
                'last_name': "O'Brien-Peña",
                'contact_number': '09171234567',
            },
        )

        self.assertEqual(response.status_code, 200, response.json())

    def test_account_creation_rejects_numbers_in_names(self):
        secretary = self._user(UserRole.BARANGAY_SECRETARY, 0)
        self.client.force_authenticate(secretary)

        response = self.client.post(reverse('user-admin-list'), {
            'email': 'digit.name@example.com',
            'first_name': 'Juan2',
            'last_name': 'Dela Cruz',
            'role': UserRole.BARANGAY_HEALTHWORKER,
            'assigned_purok': 'Purok 1',
            'credential_delivery': 'screen',
        })

        self.assertEqual(response.status_code, 400)
        self.assertIn('first_name', response.json())


class AccountCreationRulesTests(TestCase):
    """Purok is mandatory, new accounts start active, the Secretary stays active."""

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='rules_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _payload(self, **overrides):
        data = {
            'email': 'rules-staff@example.com',
            'first_name': 'Rosa',
            'last_name': 'Delacruz',
            'role': UserRole.BARANGAY_KAGAWAD_TANOD,
            'assigned_purok': 'Purok 3',
            'contact_number': '09171234567',
            'credential_delivery': 'screen',
        }
        data.update(overrides)
        return data

    def test_assigned_purok_is_required(self):
        for value in ('', '   '):
            with self.subTest(value=repr(value)):
                response = self.client.post(reverse('user-admin-list'), self._payload(assigned_purok=value))
                self.assertEqual(response.status_code, 400)
                self.assertIn('assigned_purok', response.json())

    def test_a_new_account_is_created_active(self):
        response = self.client.post(reverse('user-admin-list'), self._payload(status=UserStatus.INACTIVE))

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['status'], UserStatus.ACTIVE)
        user = User.objects.get(username=response.json()['username'])
        self.assertEqual(user.status, UserStatus.ACTIVE)
        self.assertTrue(user.is_active)
        self.assertEqual(user.assigned_purok, 'Purok 3')

    def test_the_secretary_account_cannot_be_deactivated(self):
        response = self.client.patch(
            reverse('user-admin-detail', args=[self.secretary.user_id]),
            {'status': UserStatus.INACTIVE},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('status', response.json())
        self.secretary.refresh_from_db()
        self.assertEqual(self.secretary.status, UserStatus.ACTIVE)

    def test_the_secretary_account_cannot_be_archived(self):
        response = self.client.post(
            reverse('user-admin-archive', args=[self.secretary.user_id]),
        )

        self.assertEqual(response.status_code, 400)
        self.secretary.refresh_from_db()
        self.assertEqual(self.secretary.status, UserStatus.ACTIVE)

    def test_other_officials_can_still_be_deactivated_later(self):
        created = self.client.post(reverse('user-admin-list'), self._payload())
        user_id = created.json()['user_id']

        response = self.client.patch(
            reverse('user-admin-detail', args=[user_id]),
            {'status': UserStatus.INACTIVE},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(User.objects.get(pk=user_id).status, UserStatus.INACTIVE)


class ResidentAccountEmailTests(TestCase):
    """A resident's account uses the head of the family's email — never a typed one."""

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='resident_email_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _household(self, head_email=None):
        from households.models import Household, HouseholdMember

        household = Household.objects.create(
            barangay=self.barangay, household_number='HH-EMAIL-001',
            head_of_family='Ana Reyes', contact_number='09170000000',
            address='Purok 1', purok='Purok 1', total_members=1,
            encoded_by=self.secretary,
        )
        HouseholdMember.objects.create(
            household=household, full_name='Ana Reyes', email=head_email,
            birth_date=date(1985, 5, 5), age=41, sex='Female', relationship='Head of Family',
        )
        return household

    def test_the_head_email_is_used_and_no_email_is_typed(self):
        household = self._household(head_email='ana.reyes@example.com')

        response = self.client.post(reverse('user-admin-create-resident'), {
            'household_id': str(household.household_id),
            'credential_delivery': 'screen',
        })

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['email'], 'ana.reyes@example.com')
        user = User.objects.get(pk=response.json()['user_id'])
        self.assertEqual(user.email, 'ana.reyes@example.com')
        # Names fall back to the head of the family when left blank.
        self.assertEqual(user.first_name, 'Ana')
        self.assertEqual(user.last_name, 'Reyes')

    def test_a_household_head_without_an_email_is_reported_clearly(self):
        household = self._household(head_email=None)

        response = self.client.post(reverse('user-admin-create-resident'), {
            'household_id': str(household.household_id),
            'credential_delivery': 'screen',
        })

        self.assertEqual(response.status_code, 400)
        self.assertIn('household_id', response.json())
        self.assertIn('no email address', ' '.join(response.json()['household_id']))
        self.assertFalse(User.objects.filter(role=UserRole.RESIDENT).exists())


class AccountContactNumberTests(TestCase):
    """Staff accounts carry the phone number evacuation centers reuse."""

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='contact_test_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _payload(self, **overrides):
        payload = {
            'username': 'contact_test_chair',
            'role': UserRole.BDRRMC_CHAIRPERSON,
            'status': UserStatus.ACTIVE,
            'email': 'chair.contact@example.com',
            'credential_delivery': 'screen',
            'assigned_purok': 'Purok 1',
        }
        payload.update(overrides)
        return payload

    def test_an_account_can_be_created_with_a_contact_number(self):
        response = self.client.post(
            reverse('user-admin-list'),
            self._payload(first_name='Maria', last_name='Santos', contact_number='09171234567'),
        )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['contact_number'], '09171234567')
        self.assertEqual(
            User.objects.get(username='contact_test_chair').contact_number,
            '09171234567',
        )

    def test_an_invalid_contact_number_is_rejected(self):
        response = self.client.post(
            reverse('user-admin-list'),
            self._payload(contact_number='call me maybe'),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('contact_number', response.json())

    def test_a_missing_contact_number_is_rejected(self):
        response = self.client.post(
            reverse('user-admin-list'),
            self._payload(contact_number=''),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('contact_number', response.json())
        self.assertIn('required', ' '.join(response.json()['contact_number']).lower())

    def test_the_barangay_secretary_role_cannot_be_created_from_the_forms(self):
        response = self.client.post(
            reverse('user-admin-list'),
            self._payload(role=UserRole.BARANGAY_SECRETARY),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('role', response.json())

    def test_a_profile_save_without_a_contact_number_is_rejected(self):
        self.client.force_authenticate(self.secretary)
        User.objects.filter(pk=self.secretary.pk).update(contact_number='')

        response = self.client.patch(reverse('profile'), {'first_name': 'Ana'}, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('contact_number', response.json())

    def test_the_profile_exposes_the_contact_number(self):
        self.secretary.contact_number = '09170009999'
        self.secretary.save()

        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['contact_number'], '09170009999')

    def test_profile_contact_number_is_normalized_to_plus_63(self):
        self.client.force_authenticate(self.secretary)

        response = self.client.patch(
            reverse('profile'),
            {'contact_number': '+63 917 123 4567'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.json())
        self.secretary.refresh_from_db()
        self.assertEqual(self.secretary.contact_number, '+639171234567')

    def test_profile_contact_number_must_have_exactly_ten_digits(self):
        self.client.force_authenticate(self.secretary)

        too_long = self.client.patch(
            reverse('profile'),
            {'contact_number': '+63 917 123 45678'},
            format='json',
        )
        too_short = self.client.patch(
            reverse('profile'),
            {'contact_number': '+63 917 123 45'},
            format='json',
        )

        self.assertEqual(too_long.status_code, 400)
        self.assertIn('contact_number', too_long.json())
        self.assertEqual(too_short.status_code, 400)
        self.assertIn('contact_number', too_short.json())


class UsernameChangeTests(TestCase):
    """A profile may rename itself once every 30 days."""

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.user = User.objects.create_user(
            username='rename_me', password='Correct-Horse-Battery-Staple-123!',
            first_name='Ana', last_name='Reyes', contact_number='09170001111',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.other = User.objects.create_user(
            username='already_taken', password='Correct-Horse-Battery-Staple-123!',
            first_name='Ben', last_name='Cruz', contact_number='09170002222',
            role=UserRole.BARANGAY_HEALTHWORKER, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _patch(self, payload):
        return self.client.patch(reverse('profile'), payload, format='json')

    def test_a_username_can_be_changed(self):
        response = self._patch({'username': 'ana_reyes'})

        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()['username'], 'ana_reyes')
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'ana_reyes')
        self.assertIsNotNone(self.user.username_changed_at)
        self.assertIsNotNone(response.json()['username_change_available_at'])

    def test_the_username_can_only_change_once_every_30_days(self):
        self.assertEqual(self._patch({'username': 'ana_reyes'}).status_code, 200)

        blocked = self._patch({'username': 'ana_r'})

        self.assertEqual(blocked.status_code, 400)
        self.assertIn('username', blocked.json())
        self.assertIn('30 days', ' '.join(blocked.json()['username']))
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'ana_reyes')

    def test_the_change_is_allowed_again_after_the_cooldown(self):
        self.assertEqual(self._patch({'username': 'ana_reyes'}).status_code, 200)
        User.objects.filter(pk=self.user.pk).update(
            username_changed_at=timezone.now() - timedelta(days=31),
        )
        self.user.refresh_from_db()

        response = self._patch({'username': 'ana_r'})

        self.assertEqual(response.status_code, 200, response.json())
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'ana_r')

    def test_a_username_taken_by_someone_else_is_rejected(self):
        response = self._patch({'username': 'already_taken'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('username', response.json())

    def test_keeping_the_same_username_is_allowed_while_locked(self):
        self.assertEqual(self._patch({'username': 'ana_reyes'}).status_code, 200)

        response = self._patch({'username': 'ana_reyes', 'first_name': 'Ana Maria'})

        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()['username'], 'ana_reyes')

    def test_an_invalid_username_is_rejected(self):
        response = self._patch({'username': 'not allowed spaces'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('username', response.json())


class ResidentAccountNameTests(TestCase):
    """A Resident account always belongs to the household's head of family."""

    def setUp(self):
        from households.models import Household, HouseholdMember

        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='resident_name_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.household = Household.objects.create(
            barangay=self.barangay, household_number='HH-POB-00901',
            head_of_family='Maria Santos', contact_number='09170000001',
            address='Purok 1', purok='Purok 1', total_members=2,
            encoded_by=self.secretary,
        )
        HouseholdMember.objects.create(
            household=self.household, full_name='Maria Santos', relationship='Head of Family',
            birth_date=date(1980, 1, 1), age=46, sex='Female',
            email='maria.santos@example.com', contact_number='09170000001',
        )
        HouseholdMember.objects.create(
            household=self.household, full_name='Ana Santos', relationship='Daughter',
            birth_date=date(2010, 1, 1), age=16, sex='Female',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _create(self, **overrides):
        payload = {
            'household_id': str(self.household.household_id),
            'credential_delivery': 'screen',
        }
        payload.update(overrides)
        return self.client.post(reverse('user-admin-create-resident'), payload, format='json')

    def test_the_account_name_comes_from_the_head_of_family(self):
        response = self._create()

        self.assertEqual(response.status_code, 201, response.json())
        resident = User.objects.get(user_id=response.json()['user_id'])
        self.assertEqual(resident.first_name, 'Maria')
        self.assertEqual(resident.last_name, 'Santos')
        self.assertEqual(resident.email, 'maria.santos@example.com')

    def test_client_supplied_names_are_ignored(self):
        response = self._create(first_name='Typed', last_name='Name')

        self.assertEqual(response.status_code, 201, response.json())
        resident = User.objects.get(user_id=response.json()['user_id'])
        self.assertEqual(resident.first_name, 'Maria')
        self.assertEqual(resident.last_name, 'Santos')


class AuditLogAccessTests(TestCase):
    """The audit trail is a Barangay Secretary view, scoped to their barangay."""

    def setUp(self):
        from uuid import uuid4

        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.other_barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )
        self.secretary = User.objects.create_user(
            username='audit_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.kagawad = User.objects.create_user(
            username='audit_kagawad', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.other_secretary = User.objects.create_user(
            username='audit_other_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.other_barangay, status=UserStatus.ACTIVE,
        )
        AuditLog.objects.create(
            user=self.secretary, action='Create', table_affected='households',
            record_id=uuid4(), ip_address='127.0.0.1',
        )
        AuditLog.objects.create(
            user=self.other_secretary, action='Create', table_affected='households',
            record_id=uuid4(), ip_address='127.0.0.1',
        )
        self.client = APIClient()

    def test_secretary_sees_only_their_barangays_entries(self):
        self.client.force_authenticate(self.secretary)

        response = self.client.get(reverse('audit-log-list'))

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['count'], 1)
        self.assertEqual(body['results'][0]['user_username'], 'audit_secretary')

    def test_a_non_secretary_is_refused(self):
        self.client.force_authenticate(self.kagawad)

        response = self.client.get(reverse('audit-log-list'))

        self.assertEqual(response.status_code, 403)

    def test_another_barangays_secretary_sees_only_their_own_entry(self):
        self.client.force_authenticate(self.other_secretary)

        body = self.client.get(reverse('audit-log-list')).json()

        self.assertEqual(body['count'], 1)
        self.assertEqual(body['results'][0]['user_username'], 'audit_other_secretary')

    def test_the_log_is_paginated_fifty_at_a_time(self):
        from uuid import uuid4

        AuditLog.objects.bulk_create([
            AuditLog(user=self.secretary, action='Update', table_affected='households', record_id=uuid4())
            for _ in range(55)
        ])
        self.client.force_authenticate(self.secretary)

        first = self.client.get(reverse('audit-log-list')).json()
        second = self.client.get(reverse('audit-log-list'), {'page': 2}).json()

        self.assertEqual(first['count'], 56)
        self.assertEqual(len(first['results']), 50)
        self.assertEqual(len(second['results']), 6)


class AccountListPaginationTests(TestCase):
    """The Accounts page lists one page at a time, filtered in the database.

    Most of a barangay's accounts are Residents, so the role tabs (staff /
    residents / all) have to be counted and filtered server-side too.
    """

    RESIDENT_COUNT = 55

    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.other_barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )
        self.secretary = User.objects.create_user(
            username='list_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        User.objects.create_user(
            username='list_other_barangay', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD, barangay=self.other_barangay, status=UserStatus.ACTIVE,
        )
        members = [
            User(
                username=f'acct_res_{index:03d}', password='!', role=UserRole.RESIDENT,
                barangay=self.barangay, status=UserStatus.ACTIVE, assigned_purok='Purok 2',
            )
            for index in range(1, self.RESIDENT_COUNT + 1)
        ]
        members += [
            User(
                username=f'acct_staff_{index}', password='!', role=role,
                barangay=self.barangay, status=UserStatus.ACTIVE, assigned_purok='Purok 3',
            )
            for index, role in enumerate([
                UserRole.BDRRMC_CHAIRPERSON,
                UserRole.BARANGAY_KAGAWAD_TANOD,
                UserRole.BARANGAY_HEALTHWORKER,
            ], start=1)
        ]
        User.objects.bulk_create(members)
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _list(self, **params):
        return self.client.get(reverse('user-admin-list'), params)

    def test_the_list_is_paginated_when_a_page_is_requested(self):
        first = self._list(page=1, page_size=50).json()
        second = self._list(page=2, page_size=50).json()

        # 55 residents + 3 staff created here + the acting secretary.
        self.assertEqual(first['count'], 59)
        self.assertEqual(len(first['results']), 50)
        self.assertEqual(len(second['results']), 9)

    def test_without_a_page_parameter_still_paginates(self):
        body = self._list().json()

        self.assertEqual(body['count'], 59)
        self.assertEqual(len(body['results']), 50)

    def test_the_staff_tab_excludes_residents(self):
        body = self._list(page=1, role_group='staff').json()

        self.assertEqual(body['count'], 4)
        self.assertEqual({row['role'] for row in body['results']}, {
            UserRole.BARANGAY_SECRETARY,
            UserRole.BDRRMC_CHAIRPERSON,
            UserRole.BARANGAY_KAGAWAD_TANOD,
            UserRole.BARANGAY_HEALTHWORKER,
        })

    def test_search_and_purok_filters_run_before_pagination(self):
        searched = self._list(page=1, search='acct_res_001').json()
        by_purok = self._list(page=1, purok='Purok 2').json()

        self.assertEqual(searched['count'], 1)
        self.assertEqual(searched['results'][0]['username'], 'acct_res_001')
        self.assertEqual(by_purok['count'], self.RESIDENT_COUNT)

    def test_role_counts_match_the_tabs(self):
        counts = self.client.get(reverse('user-admin-role-counts')).json()

        self.assertEqual(counts['total'], 59)
        self.assertEqual(counts['staff'], 4)
        self.assertEqual(counts['residents'], self.RESIDENT_COUNT)

    def test_role_counts_follow_the_current_search(self):
        counts = self.client.get(reverse('user-admin-role-counts'), {'search': 'acct_staff'}).json()

        self.assertEqual(counts['total'], 3)
        self.assertEqual(counts['staff'], 3)
        self.assertEqual(counts['residents'], 0)


class SessionLifecycleTests(TestCase):
    """Rotation persistence, absolute session lifetime and forced logout."""

    PASSWORD = 'Correct-Horse-Battery-Staple-789!'

    @classmethod
    def setUpTestData(cls):
        cls.barangay = Barangay.objects.create(
            name='Poblacion',
            municipality='Baclayon',
            province='Bohol',
            contact_number='09171234567',
        )
        cls.secretary = User.objects.create_user(
            username='session_secretary',
            email='session-secretary@example.com',
            password=cls.PASSWORD,
            role=UserRole.BARANGAY_SECRETARY,
            status=UserStatus.ACTIVE,
            barangay=cls.barangay,
            assigned_purok='Purok 1',
        )
        cls.target = User.objects.create_user(
            username='session_target',
            email='session-target@example.com',
            password=cls.PASSWORD,
            role=UserRole.BARANGAY_KAGAWAD_TANOD,
            status=UserStatus.ACTIVE,
            barangay=cls.barangay,
            assigned_purok='Purok 1',
        )

    def setUp(self):
        self.api = APIClient()

    def _login(self, user):
        response = self.client.post(
            reverse('login'),
            {'username': user.username, 'password': self.PASSWORD},
            REMOTE_ADDR='203.0.113.20',
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def _refresh(self, refresh_token):
        return self.client.post(reverse('login-refresh'), {'refresh': refresh_token})

    def _auth_client(self, access_token):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        return client

    def test_refresh_rotation_returns_a_working_new_token_and_blacklists_the_old_one(self):
        session = self._login(self.target)
        old_access = session['access']
        old_refresh = session['refresh']
        old_expiry = RefreshToken(old_refresh)['exp']

        rotated = self._refresh(old_refresh)
        self.assertEqual(rotated.status_code, 200, rotated.content)
        new_access = rotated.json()['access']
        new_refresh = rotated.json()['refresh']

        self.assertNotEqual(new_refresh, old_refresh)
        self.assertNotEqual(new_access, old_access)

        # The old token was rotated out and must not be usable again.
        self.assertEqual(self._refresh(old_refresh).status_code, 401)

        # Absolute session lifetime is preserved: rotation must not silently
        # extend the 7-day refresh window into a sliding one.
        new_expiry = RefreshToken(new_refresh)['exp']
        self.assertLessEqual(new_expiry, old_expiry)
        self.assertGreaterEqual(new_expiry, old_expiry - 2)

        # The rotated token the frontend persists must be usable once.
        second_rotation = self._refresh(new_refresh)
        self.assertEqual(second_rotation.status_code, 200, second_rotation.content)

    def test_expired_refresh_token_is_rejected(self):
        expired = RefreshToken.for_user(self.target)
        expired.set_exp(lifetime=timedelta(seconds=-1))

        response = self._refresh(str(expired))
        self.assertEqual(response.status_code, 401)

    def test_expired_access_token_is_rejected(self):
        expired = AccessToken.for_user(self.target)
        expired.set_exp(lifetime=timedelta(seconds=-1))

        response = self._auth_client(str(expired)).get(reverse('profile'))
        self.assertEqual(response.status_code, 401)

    def test_deactivation_via_account_api_revokes_access_and_refresh_tokens(self):
        session = self._login(self.target)
        target_access = session['access']
        target_refresh = session['refresh']

        secretary_session = self._login(self.secretary)
        admin_client = self._auth_client(secretary_session['access'])

        # The account is still usable before deactivation.
        self.assertEqual(
            self._auth_client(target_access).get(reverse('profile')).status_code,
            200,
        )

        response = admin_client.patch(
            reverse('user-admin-detail', args=[self.target.user_id]),
            {'status': UserStatus.INACTIVE},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)

        self.target.refresh_from_db()
        self.assertEqual(self.target.status, UserStatus.INACTIVE)
        self.assertFalse(self.target.is_active)

        # Existing access token is refused immediately, not after 15 minutes.
        self.assertEqual(
            self._auth_client(target_access).get(reverse('profile')).status_code,
            401,
        )
        # The still-unexpired refresh token cannot mint a new session either.
        self.assertEqual(self._refresh(target_refresh).status_code, 401)

        self.assertTrue(
            BlacklistedToken.objects.filter(token__user=self.target).exists()
        )

    def test_refresh_is_rejected_for_a_deactivated_account_even_without_api_patch(self):
        session = self._login(self.target)

        # Bypass save() so is_active stays True: the status check alone must
        # refuse the refresh, even with a stale Django flag.
        User.objects.filter(pk=self.target.pk).update(status=UserStatus.INACTIVE)
        self.target.refresh_from_db()
        self.assertTrue(self.target.is_active)

        self.assertEqual(self._refresh(session['refresh']).status_code, 401)

    def test_access_token_is_rejected_when_only_the_status_is_inactive(self):
        session = self._login(self.target)

        # Same stale-flag simulation for an already-issued access token.
        User.objects.filter(pk=self.target.pk).update(status=UserStatus.INACTIVE)
        self.target.refresh_from_db()
        self.assertTrue(self.target.is_active)

        response = self._auth_client(session['access']).get(reverse('profile'))
        self.assertEqual(response.status_code, 401)

    def test_logout_revokes_a_refresh_token_without_an_access_token(self):
        session = self._login(self.target)

        # The access token may already be expired when a user signs out or an
        # idle timer fires; the refresh token is the credential being revoked.
        response = self.client.post(reverse('logout'), {'refresh': session['refresh']})
        self.assertEqual(response.status_code, 200, response.content)

        self.assertEqual(self._refresh(session['refresh']).status_code, 401)

    def test_model_save_keeps_status_and_is_active_in_sync(self):
        self.target.status = UserStatus.INACTIVE
        self.target.save(update_fields=['status'])
        self.target.refresh_from_db()
        self.assertFalse(self.target.is_active)

        self.target.status = UserStatus.ACTIVE
        self.target.save(update_fields=['status'])
        self.target.refresh_from_db()
        self.assertTrue(self.target.is_active)

    def test_directly_clearing_is_active_does_not_bypass_the_status_check(self):
        # `status` remains the source of truth: clearing the Django flag on an
        # otherwise-Active account must not be a supported deactivation path,
        # and the account must still be refused by the status check.
        self.target.is_active = False
        self.target.save(update_fields=['is_active'])
        self.target.refresh_from_db()

        self.assertEqual(self.target.status, UserStatus.ACTIVE)
        self.assertTrue(self.target.is_active)

    def test_direct_deactivation_revokes_tokens_through_the_signal(self):
        session = self._login(self.target)

        # A save outside the account API (admin/shell) must also end sessions.
        self.target.status = UserStatus.INACTIVE
        self.target.save()

        self.assertFalse(self.target.is_active)
        self.assertTrue(
            BlacklistedToken.objects.filter(token__user=self.target).exists()
        )
        self.assertEqual(self._refresh(session['refresh']).status_code, 401)

    def test_inactive_and_archived_accounts_cannot_log_in(self):
        # Stale is_active=True must still be refused by the status check.
        User.objects.filter(pk=self.target.pk).update(status=UserStatus.INACTIVE)
        inactive = self.client.post(
            reverse('login'),
            {'username': self.target.username, 'password': self.PASSWORD},
            REMOTE_ADDR='203.0.113.21',
        )
        self.assertEqual(inactive.status_code, 401)
        self.assertNotIn('access', inactive.json())

        User.objects.filter(pk=self.target.pk).update(
            status=UserStatus.ARCHIVED,
            is_active=False,
        )
        archived = self.client.post(
            reverse('login'),
            {'username': self.target.username, 'password': self.PASSWORD},
            REMOTE_ADDR='203.0.113.22',
        )
        self.assertEqual(archived.status_code, 401)

    def test_last_active_secretary_cannot_demote_themselves(self):
        session = self._login(self.secretary)
        admin = self._auth_client(session['access'])

        response = admin.patch(
            reverse('user-admin-detail', args=[self.secretary.user_id]),
            {'role': UserRole.BARANGAY_KAGAWAD_TANOD},
            format='json',
        )

        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('role', response.json())
        self.secretary.refresh_from_db()
        self.assertEqual(self.secretary.role, UserRole.BARANGAY_SECRETARY)

    def test_secretary_can_be_demoted_when_another_active_secretary_exists(self):
        User.objects.create_user(
            username='second_session_secretary',
            email='second-secretary@example.com',
            password=self.PASSWORD,
            role=UserRole.BARANGAY_SECRETARY,
            status=UserStatus.ACTIVE,
            barangay=self.barangay,
            assigned_purok='Purok 1',
        )
        session = self._login(self.secretary)
        admin = self._auth_client(session['access'])

        response = admin.patch(
            reverse('user-admin-detail', args=[self.secretary.user_id]),
            {'role': UserRole.BARANGAY_KAGAWAD_TANOD},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.secretary.refresh_from_db()
        self.assertEqual(self.secretary.role, UserRole.BARANGAY_KAGAWAD_TANOD)

class HealthworkerPurokAssignmentTests(TestCase):
    def setUp(self):
        cache.clear()
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='purok_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE, assigned_purok='Purok 1',
        )
        self.healthworker = User.objects.create_user(
            username='purok_bhw', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_HEALTHWORKER, barangay=self.barangay,
            status=UserStatus.ACTIVE, assigned_purok='Purok 1',
        )
        self.client = APIClient()

    def test_secretary_can_reassign_a_healthworker_purok(self):
        self.client.force_authenticate(self.secretary)

        response = self.client.patch(
            reverse('user-admin-detail', args=[self.healthworker.user_id]),
            {'assigned_purok': 'Purok 4'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.json())
        self.healthworker.refresh_from_db()
        self.assertEqual(self.healthworker.assigned_purok, 'Purok 4')

    def test_profile_exposes_the_healthworker_assigned_purok(self):
        self.client.force_authenticate(self.healthworker)

        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['assigned_purok'], 'Purok 1')
