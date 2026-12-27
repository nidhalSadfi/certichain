class SecurityHeadersMiddleware:
    """Only allows scripts, styles and requests from this site, which contains any cross-site scripting."""

    HEADERS = {
        "Content-Security-Policy": "; ".join(
            [
                "default-src 'self'",
                "img-src 'self' data: blob:",
                "media-src 'self' blob:",
                "object-src 'none'",
                "base-uri 'none'",
                "form-action 'self'",
                "frame-ancestors 'none'",
            ]
        ),
        "Permissions-Policy": "camera=(self), microphone=(), geolocation=()",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        for name, value in self.HEADERS.items():
            response.headers.setdefault(name, value)
        if request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response
