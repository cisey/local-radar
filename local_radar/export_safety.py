"""Boundary checks for spreadsheet text and clickable public Maps links."""
from urllib.parse import parse_qsl, unquote, urlsplit
import unicodedata

_MAPS_HOSTS = {"www.google.com", "google.com", "maps.google.com", "www.google.com.tr"}
_FORMULA_STARTS = "=+-@＝＋－＠"


def csv_cell(value):
    """Neutralize formula-like text in CSV, leaving numeric values unchanged.

    CSV does not encode cell types. JSON and the internal source remain unchanged;
    XLSX is preferred for spreadsheet use (explicit string cells).
    """
    if isinstance(value, str):
        for ch in value:
            if ch in "\t\r\n" or ch in _FORMULA_STARTS:
                return "'" + value
            if not (ch.isspace() or unicodedata.category(ch) == "Cf"):
                break
    return value


def allowed_maps_url(value):
    """Only direct, absolute HTTPS Google Maps URLs become clickable.

    Preserve the raw URL for private review; do not repair/resolve untrusted
    links or accept shorteners, redirects, credentials, ports or dot segments.
    This verifies structure, not a place's identity or coordinates.
    """
    if (not isinstance(value, str) or not value or len(value) > 32767
            or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 or ch == "\\" for ch in value)):
        return False
    try:
        parts = urlsplit(value)
        if parts.scheme != "https" or parts.netloc.lower() not in _MAPS_HOSTS:
            return False
        decoded_path = unquote(parts.path)
        if ("\\" in decoded_path or any(ord(ch) < 32 or ord(ch) == 127 for ch in decoded_path)
                or any(segment in {".", ".."} for segment in decoded_path.split("/"))):
            return False
        if parts.path.startswith(("/maps/place/", "/maps/search/")):
            return True
        # Other supported direct Maps links carry a search or place ID in
        # the query (e.g. /maps?cid=123, /maps/search?api=1&query=...).
        if parts.path in {"/maps", "/maps/", "/maps/place", "/maps/search"} or (
                parts.netloc.lower() == "maps.google.com" and parts.path in {"", "/"}):
            return any(k in {"q", "query", "cid", "ll", "query_place_id"} and v
                       for k, v in parse_qsl(parts.query))
    except (ValueError, UnicodeError):
        return False
    return False
