"""CORS policy for Flutter web development."""

from fnmatch import fnmatch

from django.conf import settings
from django.http import HttpResponse


class LocalDevelopmentCorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        allowed = origin and any(fnmatch(origin, rule) for rule in settings.CORS_ALLOWED_ORIGINS)
        response = HttpResponse(status=204) if request.method == "OPTIONS" and allowed else self.get_response(request)
        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Vary"] = "Origin"
            response["Access-Control-Allow-Methods"] = "GET, POST, PATCH, PUT, DELETE, OPTIONS"
            response["Access-Control-Allow-Headers"] = "Authorization, Content-Type, Accept"
        return response
