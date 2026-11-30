"""Roblox web URL and deeplink URI parser for Watchdog launch/reconnect."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

_ROBLOX_HOSTS = {"roblox.com", "www.roblox.com", "web.roblox.com", "m.roblox.com"}
_GAMES_PATH_RE = re.compile(r"^/(?:[a-z]{2}(?:-[a-z]{2})?/)?games/(\d+)(?:/|$)", re.IGNORECASE)
_LINK_CODE_VALID_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _extract_ci_param(params: dict[str, list[str]], *names: str) -> str:
    lowered = {k.lower(): v for k, v in params.items()}
    for name in names:
        values = lowered.get(name.lower())
        if values:
            candidate = values[0].strip()
            if candidate:
                return candidate
    return ""


def is_roblox_share_url(raw_url: str) -> bool:
    """Return True if raw_url is a short roblox.com/share?... link lacking placeId."""
    if not isinstance(raw_url, str):
        return False
    text = raw_url.strip()
    if not text:
        return False
    candidate = text if "://" in text else f"https://{text}"
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    if host not in _ROBLOX_HOSTS:
        return False
    path = parsed.path.lower().rstrip("/")
    return path == "/share" or path.startswith("/share/") or path.endswith("/share")


def parse_roblox_launch_uri(raw_url: str) -> str | None:
    """Parse a Roblox place/VIP URL or roblox:// URI into normalized roblox://placeId=... URI.

    Returns None for empty, invalid, or unsupported short share URLs.
    """
    if not isinstance(raw_url, str):
        return None
    text = raw_url.strip()
    if not text:
        return None

    lower = text.lower()
    if lower.startswith("roblox://"):
        parsed = urlparse(text)
        # Support both `roblox://placeId=123&linkCode=abc` and `roblox://experiences/start?placeId=123`
        kv_source = parsed.query
        if not kv_source and "=" in parsed.netloc:
            kv_source = parsed.netloc
        elif not kv_source and "=" in parsed.path:
            kv_source = parsed.path.lstrip("/")
        params = parse_qs(kv_source, keep_blank_values=False)
        place_id = _extract_ci_param(params, "placeId")
        if not place_id.isdigit():
            return None
        link_code = _extract_ci_param(params, "linkCode", "privateServerLinkCode")
        if link_code and not _LINK_CODE_VALID_RE.fullmatch(link_code):
            return None
        if link_code:
            return f"roblox://placeId={place_id}&linkCode={link_code}"
        return f"roblox://placeId={place_id}"

    candidate = text if "://" in text else f"https://{text}"
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return None

    if parsed.scheme.lower() not in ("http", "https"):
        return None
    host = (parsed.hostname or "").lower()
    if host not in _ROBLOX_HOSTS:
        return None

    match = _GAMES_PATH_RE.match(parsed.path or "")
    if not match:
        return None
    place_id = match.group(1)
    if not place_id.isdigit():
        return None

    params = parse_qs(parsed.query, keep_blank_values=False)
    link_code = _extract_ci_param(params, "privateServerLinkCode", "linkCode")
    if link_code:
        if not _LINK_CODE_VALID_RE.fullmatch(link_code):
            return None
        return f"roblox://placeId={place_id}&linkCode={link_code}"
    return f"roblox://placeId={place_id}"
