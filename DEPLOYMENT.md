# SAFE-ALERT deployment guide

This guide describes a provider-neutral Linux deployment. It assumes PostgreSQL, a TLS-terminating reverse proxy or platform router, and a separate static frontend host. Do not deploy with Django's development server.

## Required services

- A Linux application service running Python 3.12+ and Gunicorn.
- PostgreSQL 15+ with automated backups and TLS connections.
- A static host for the built Vue application, with SPA history fallback to `index.html`.
- Persistent shared storage mounted at `DJANGO_MEDIA_ROOT`. User uploads include protected profile, evacuation-center, announcement, and map images. Local ephemeral disk is not suitable, and multiple API instances must share the same media files.
- A scheduler or worker process if asynchronous SMS delivery is enabled.

## Configure secrets and URLs

Copy `backend/.env.example` into the hosting platform's secret/environment settings. Generate a fresh `DJANGO_SECRET_KEY`; do not use the example value. Set the real database URL, API host, frontend origin, and persistent media path. Percent-encode reserved characters in database URL usernames and passwords.

Set `DJANGO_BEHIND_HTTPS_PROXY=True` only when the trusted platform proxy sets `X-Forwarded-Proto` and prevents clients from supplying that header directly. Set `DJANGO_ALLOWED_HOSTS` to API hostnames only. Configure CORS and CSRF trusted origins with the exact HTTPS frontend origin. Keep `DJANGO_DEBUG=False`.

HSTS is enabled for the API host when HTTPS redirect is enabled. Leave the example's subdomain and preload options off unless every affected subdomain is permanently HTTPS-only and the organization has reviewed the browser-policy consequences.

Email and SMS are intentionally configured for dry-run mode in the example. Set `EMAIL_DRY_RUN=False` only after SMTP credentials and password-reset delivery have been verified. Set `SMS_DRY_RUN=False` only after the SMS account, recipient consent/operations process, and budget are approved.

## Build and release

Run release steps once per release, before starting application workers:

```sh
cd backend
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py collectstatic --noinput
```

Build the frontend with the production API URL available at build time:

```sh
cd frontend
npm ci
npm run build
```

Publish `frontend/dist` to the static host. Configure unknown frontend routes to serve `index.html`. Start the API from `backend` with the platform's port:

```sh
gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3 --timeout 60
```

Tune worker count to the host's memory and CPU limits. Configure the platform's health probe to request `/api/health/`; it returns only an `ok` or `unavailable` status and checks database connectivity.

## Uploads, backups, and operations

Mount persistent shared storage at `DJANGO_MEDIA_ROOT`, restrict write access to the application, and include that directory in encrypted backups. Database backups and uploads must be restored together to keep file references valid. Test restore procedures before a live rollout. Keep a rollback copy of the prior application build and database migration plan.

When `SMS_ASYNC=True`, run one scheduler/worker command continuously or on a short interval:

```sh
python manage.py dispatch_sms_queue
```

Monitor platform logs for application errors and failed SMS queue items. Django logs go to stdout. Keep database credentials, secret keys, SMTP credentials, SMS keys, generated account credentials, and database dumps out of Git.

## Deployment limitations to settle before public use

- This project stores uploaded files on disk. Choose and configure shared persistent storage or replace the storage backend with a private object store before scaling to multiple API instances.
- Dashboard priority classifications are screening outputs. Confirm the underlying assessment logic with local disaster-response authorities before using it for real evacuation decisions.
- SMS and email providers, sender identities, account ownership, consent procedures, and operating budgets must be established by the deploying organization.
- A successful application build does not replace a production rehearsal with a restored database backup, real HTTPS routing, account recovery, upload access, and provider dry runs.
