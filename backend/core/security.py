"""Small, dependency-free browser security protections for Django responses."""

from django.conf import settings


class SecurityHeadersMiddleware:
    """Attach restrictive headers without changing API response bodies.

    Vue escapes interpolated text by default, and this Content-Security-Policy
    limits the impact if a future template accidentally introduces an XSS flaw.
    Inline styles remain allowed because the current frontend uses Tailwind's
    generated utility styles; scripts are intentionally never allowed inline.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault(
            'Content-Security-Policy',
            "default-src 'self'; "
            "base-uri 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "form-action 'self'; "
            "img-src 'self' data: blob:; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; "
            "connect-src 'self';",
        )
        response.headers.setdefault('Permissions-Policy', 'camera=(), geolocation=(), microphone=(), payment=(), usb=()')
        response.headers.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
        response.headers.setdefault('Cross-Origin-Resource-Policy', self._resource_policy(request))
        return response

    @staticmethod
    def _resource_policy(request):
        """Decide how other origins may embed this response.

        Uploaded media is public content, and it is served from the API origin
        while the SPA runs on its own origin — Vite on :5173 against Django on
        :8000 in development, and a CDN or object store in production. Sending
        the default ``same-origin`` policy for those files made browsers throw
        every uploaded photo away as a cross-origin resource, so a center with
        a stored photo still rendered the placeholder. Only ``MEDIA_URL``
        requests are relaxed; API and admin responses stay ``same-origin``,
        where CORS already governs script access.
        """
        media_url = settings.MEDIA_URL or ''
        if media_url.startswith('/') and request.path.startswith(media_url):
            return 'cross-origin'
        return 'same-origin'
