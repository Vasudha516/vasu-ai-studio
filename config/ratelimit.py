"""Small cache-based rate limiter (per user, or per IP for anonymous visitors).

Note: the default cache is per-process memory, so limits are approximate when several
gunicorn workers run. That is fine for abuse protection; use Redis for exact limits.
"""
from functools import wraps

from django.core.cache import cache
from django.http import HttpResponse, JsonResponse


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def over_limit(request, name, limit, window):
    ident = f"u{request.user.pk}" if getattr(request, "user", None) and request.user.is_authenticated else client_ip(request)
    key = f"rl:{name}:{ident}"
    if cache.add(key, 1, window):
        return False
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, window)
        count = 1
    return count > limit


def rate_limit_json(name, limit=30, window=60):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if over_limit(request, name, limit, window):
                return JsonResponse({"error": "Too many requests. Please wait a minute and try again."}, status=429)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def rate_limit_html(name, limit=10, window=300):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method == "POST" and over_limit(request, name, limit, window):
                return HttpResponse("Too many attempts. Please wait a few minutes and try again.", status=429)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
