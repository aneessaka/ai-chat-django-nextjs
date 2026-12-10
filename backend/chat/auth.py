"""JWT read from an httpOnly cookie instead of an Authorization header.

Keeping the token out of JavaScript's reach means an XSS bug in the frontend
cannot walk away with a session.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()


class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        header = self.get_header(request)
        if header is not None:
            return super().authenticate(request)

        raw_token = request.COOKIES.get(settings.ACCESS_COOKIE)
        if not raw_token:
            return None
        validated = self.get_validated_token(raw_token)
        return self.get_user(validated), validated


def user_id_from_cookie(request):
    """Token check for the plain-async streaming view, which sits outside DRF."""
    raw_token = request.COOKIES.get(settings.ACCESS_COOKIE)
    if not raw_token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            raw_token = auth[7:]
    if not raw_token:
        return None
    try:
        return AccessToken(raw_token)["user_id"]
    except (TokenError, InvalidToken, KeyError):
        return None


def set_auth_cookies(response, access, refresh=None):
    common = {
        "httponly": True,
        "secure": settings.AUTH_COOKIE_SECURE,
        "samesite": settings.AUTH_COOKIE_SAMESITE,
        "domain": settings.AUTH_COOKIE_DOMAIN,
        "path": "/",
    }
    response.set_cookie(settings.ACCESS_COOKIE, str(access), **common)
    if refresh is not None:
        response.set_cookie(settings.REFRESH_COOKIE, str(refresh), **common)
    return response


def clear_auth_cookies(response):
    for name in (settings.ACCESS_COOKIE, settings.REFRESH_COOKIE):
        response.delete_cookie(name, path="/", domain=settings.AUTH_COOKIE_DOMAIN)
    return response
