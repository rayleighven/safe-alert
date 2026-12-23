from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('DJANGO_SECRET_KEY')

DEBUG = config('DJANGO_DEBUG', default=False, cast=bool)

# Comma-separated environment variables keep deployment-specific addresses out
# of source code. Never use '*' here: it makes Host-header attacks possible.
ALLOWED_HOSTS = [host.strip() for host in config('DJANGO_ALLOWED_HOSTS', default='localhost,127.0.0.1').split(',') if host.strip()]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'axes',
    'core',
    'accounts',
    'households',
    'evacuation_centers',
    'announcements',
    'maps',
    'reports',
    'situation_reports',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'core.security.SecurityHeadersMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'axes.middleware.AxesMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

DATABASE_URL = config('DATABASE_URL', default='').strip()

if DATABASE_URL:
    _db = urlparse(DATABASE_URL)
    _db_query = parse_qs(_db.query)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': _db.path.lstrip('/'),
            'USER': unquote(_db.username or ''),
            'PASSWORD': unquote(_db.password or ''),
            'HOST': _db.hostname or '',
            'PORT': str(_db.port or 5432),
            'OPTIONS': {'sslmode': _db_query.get('sslmode', [config('DB_SSLMODE', default='require')])[0]},
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': config('DB_NAME'),
            'USER': config('DB_USER'),
            'PASSWORD': config('DB_PASSWORD'),
            'HOST': config('DB_HOST'),
            'PORT': config('DB_PORT'),
            # PostgreSQL verifies encrypted connections in production when the
            # deployment supplies sslmode=verify-full (and a CA certificate, if
            # required by the provider). "prefer" keeps local development simple.
            'OPTIONS': {'sslmode': config('DB_SSLMODE', default='prefer')},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Manila'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = Path(config('DJANGO_STATIC_ROOT', default=str(BASE_DIR / 'staticfiles'))).resolve()
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}
MEDIA_URL = '/media/'
# Can be mounted to a persistent volume in hosted deployments; file names in
# the database remain stable across restarts and API instances.
MEDIA_ROOT = Path(config('DJANGO_MEDIA_ROOT', default=str(BASE_DIR / 'media'))).resolve()

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'accounts.User'

CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in config('CORS_ALLOWED_ORIGINS', default='http://localhost:5173').split(',')
    if origin.strip()
]
# Authentication is sent in an Authorization header, not a cross-site cookie.
CORS_ALLOW_CREDENTIALS = False
CORS_ALLOW_METHODS = ['DELETE', 'GET', 'OPTIONS', 'PATCH', 'POST', 'PUT']
CORS_ALLOW_HEADERS = ['accept', 'authorization', 'content-type', 'origin', 'user-agent', 'x-csrftoken', 'x-requested-with']
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in config('CSRF_TRUSTED_ORIGINS', default='http://localhost:5173').split(',')
    if origin.strip()
]

# Browser and transport protections. SSL redirect/HSTS are deliberately
# disabled for local HTTP development but enabled by default in production.
BEHIND_HTTPS_PROXY = config('DJANGO_BEHIND_HTTPS_PROXY', default=False, cast=bool)
TRUSTED_PROXY_COUNT = max(config('DJANGO_NUM_PROXIES', default=1 if BEHIND_HTTPS_PROXY else 0, cast=int), 0)
SECURE_SSL_REDIRECT = config('DJANGO_SECURE_SSL_REDIRECT', default=not DEBUG, cast=bool)
if BEHIND_HTTPS_PROXY:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_HSTS_SECONDS = 31_536_000 if SECURE_SSL_REDIRECT else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = config(
    'DJANGO_HSTS_INCLUDE_SUBDOMAINS', default=False, cast=bool,
)
SECURE_HSTS_PRELOAD = config('DJANGO_HSTS_PRELOAD', default=False, cast=bool)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
SESSION_COOKIE_SECURE = SECURE_SSL_REDIRECT
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Strict'
CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT
CSRF_COOKIE_SAMESITE = 'Strict'

# Reject unexpectedly large request bodies before they consume server memory.
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

AUTHENTICATION_BACKENDS = [
    'axes.backends.AxesStandaloneBackend',  # must be first
    'django.contrib.auth.backends.ModelBackend',
]

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        # Blocks calls from accounts still using an administrator-generated
        # temporary password, except the endpoints needed to replace it.
        'accounts.authentication.PendingPasswordChangeJWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    # List endpoints are paginated by default (50 per page, clamp at 200) so a
    # single request can never download a whole table.
    'DEFAULT_PAGINATION_CLASS': 'core.pagination.StandardResultsSetPagination',
    'PAGE_SIZE': 50,
    'DEFAULT_THROTTLE_CLASSES': (
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ),
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/hour',
        'user': '1000/hour',
        # django-axes is the stricter credential-stuffing defence; this is an
        # additional per-IP burst limit that also protects the login endpoint.
        'login': '10/minute',
        'password_reset_request': '5/hour',
        'password_reset_confirm': '10/hour',
    },
    'NUM_PROXIES': TRUSTED_PROXY_COUNT,
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'user_id',
    'USER_ID_CLAIM': 'user_id',
    'UPDATE_LAST_LOGIN': True,
    # A disabled/archived account must not be able to exchange a still-valid
    # refresh token for a new access token. `is_active` alone is insufficient
    # because the account API changes `status`.
    'USER_AUTHENTICATION_RULE': 'accounts.authentication.is_active_account',
}

# django-axes: lock an account/IP after 3 failed login attempts, 1-minute cooldown.
# Field personnel (Kagawad/Tanod) may need urgent access during an active
# disaster, so we do NOT rely on cooldown alone — an admin can unlock early
# via `python manage.py axes_reset` or the Django admin's "Access attempts" panel.
AXES_ENABLED = True
AXES_FAILURE_LIMIT = 3
# django-axes 8.x reads AXES_COOLOFF_TIME (not AXES_COOLDOWN_TIME).
# A nested list uses the username/IP combination as the lockout key; a flat
# list creates separate username-only and IP-only lockout keys.
AXES_COOLOFF_TIME = timedelta(minutes=1)
AXES_LOCKOUT_PARAMETERS = [['username', 'ip_address']]
AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT = False
AXES_RESET_ON_SUCCESS = True
AXES_CLIENT_IP_CALLABLE = 'core.utils.get_client_ip'

# Do not leak passwords, access tokens, or API keys in Django error emails.
DEFAULT_EXCEPTION_REPORTER_FILTER = 'django.views.debug.SafeExceptionReporterFilter'

# Email (SMTP). Django's built-in email backend sends through SMTP; a separate
# Python package is not needed. Credentials belong in .env / a secret store.
EMAIL_DRY_RUN = config('EMAIL_DRY_RUN', default=True, cast=bool)
EMAIL_BACKEND = config('EMAIL_BACKEND', default='django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = config('EMAIL_HOST', default='')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_USE_SSL = config('EMAIL_USE_SSL', default=False, cast=bool)
EMAIL_TIMEOUT = config('EMAIL_TIMEOUT', default=10, cast=int)
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default='SAFE-ALERT <no-reply@localhost>')
SERVER_EMAIL = DEFAULT_FROM_EMAIL
PASSWORD_RESET_OTP_TTL_MINUTES = config('PASSWORD_RESET_OTP_TTL_MINUTES', default=10, cast=int)
PASSWORD_RESET_OTP_MAX_ATTEMPTS = config('PASSWORD_RESET_OTP_MAX_ATTEMPTS', default=5, cast=int)

# SMS gateway (supports 'philsms' and 'semaphore'). SMS_DRY_RUN defaults to True
# so the app is safe to run with no credentials at all — nothing gets sent,
# nothing gets spent, until this is explicitly set to False in .env once real
# credentials exist. Switching providers or going live is just an env var
# change, not a code change.
SMS_PROVIDER = config('SMS_PROVIDER', default='philsms').strip().lower()
SMS_DRY_RUN = config('SMS_DRY_RUN', default=True, cast=bool)
# When true, a broadcast is queued (one Pending SMSLog per recipient) and the
# request returns immediately; `python manage.py dispatch_sms_queue` performs
# the gateway calls. Keep false for small barangays / local development.
SMS_ASYNC = config('SMS_ASYNC', default=False, cast=bool)
# PhilSMS (dashboard.philsms.com — legacy accounts use app.philsms.com)
PHILSMS_BASE_URL = config('PHILSMS_BASE_URL', default='https://dashboard.philsms.com').strip().rstrip('/')
PHILSMS_API_TOKEN = config('PHILSMS_API_TOKEN', default='').strip()
PHILSMS_SENDER_ID = config('PHILSMS_SENDER_ID', default='PhilSMS').strip()
# Semaphore (semaphore.co) — retained so switching back only needs SMS_PROVIDER=semaphore
SEMAPHORE_API_KEY = config('SEMAPHORE_API_KEY', default='')

# Write application logs to stdout so the hosting platform can collect them.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {'format': '{levelname} {asctime} {name}: {message}', 'style': '{'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'standard'},
    },
    'root': {'handlers': ['console'], 'level': config('DJANGO_LOG_LEVEL', default='INFO')},
    'loggers': {
        'django.request': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
    },
}
