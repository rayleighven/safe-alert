from datetime import date, timedelta
from unittest.mock import patch

from axes.models import AccessAttempt
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from core.choices import UserRole, UserStatus
from core.models import Barangay

from .models import PasswordResetCode, User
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
        usernames = {account['username'] for account in response.json()}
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


class UsernameChangeTests(TestCase):
    """A profile may rename itself once every 30 days."""

    def setUp(self):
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

