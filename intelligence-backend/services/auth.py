"""Bearer-token authentication shared with the Go identity service."""

import base64
import hashlib
import hmac
import json
import time

from django.conf import settings
from rest_framework import authentication, exceptions, permissions


def _decode(segment):
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def verify_token(token):
    try:
        payload_segment, signature_segment = token.split(".", 1)
    except ValueError as error:
        raise ValueError("malformed token") from error

    secret = getattr(settings, "AUTH_SECRET", "").encode()
    if not secret:
        raise ValueError("auth secret is not configured")

    expected = hmac.new(
        secret, payload_segment.encode(), hashlib.sha256
    ).digest()
    provided = _decode(signature_segment)

    if not hmac.compare_digest(expected, provided):
        raise ValueError("invalid token signature")

    payload = json.loads(_decode(payload_segment))
    if not payload.get("exp") or float(payload["exp"]) <= time.time():
        raise ValueError("token expired")

    return payload


class TokenUser:
    """Minimal user object for DRF's request.user."""

    is_authenticated = True
    is_anonymous = False

    def __init__(self, payload):
        self.payload = payload
        self.username = payload.get("sub", "")
        self.role = payload.get("role", "")
        self.astronaut_id = payload.get("astronaut_id", "")

    def __str__(self):
        return self.username


class SharedTokenAuthentication(authentication.BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return None

        token = header[len("Bearer "):].strip()
        if not token:
            return None

        try:
            payload = verify_token(token)
        except (ValueError, json.JSONDecodeError) as error:
            raise exceptions.AuthenticationFailed(
                "Invalid or expired token"
            ) from error

        return TokenUser(payload), payload


class IsAuthenticatedOrDev(permissions.BasePermission):
    def has_permission(self, request, view):
        if not getattr(settings, "AUTH_REQUIRED", True):
            return True
        return bool(getattr(request, "auth", None))


def ensure_astronaut_access(request, astronaut_id):
    payload = getattr(request, "auth", None)
    if not payload:
        return
    if payload.get("role") != "ASTRONAUT":
        return
    if str(payload.get("astronaut_id")) != str(astronaut_id):
        raise exceptions.PermissionDenied(
            "You may only access your own health data."
        )


def require_personnel(request):
    payload = getattr(request, "auth", None)
    if not payload:
        return
    if payload.get("role") != "PERSONNEL":
        raise exceptions.PermissionDenied("Personnel access required.")
