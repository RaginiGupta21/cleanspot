"""Address search: turn a typed address or landmark into coordinates.

Uses OpenStreetMap's free Nominatim service. Please respect its usage policy: identify your app (set CLEANSPOT_CONTACT),
at most one request per second (enforced here), cache results (done here), and don't use it for bulk lookups. For heavy use,
point CLEANSPOT_GEOCODER_URL at your own Nominatim instance or another provider.

Privacy: the text a person types is sent to that third-party service. The app says so on the page. Only coordinates and a short
label are stored; the full typed address is not kept.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from config import settings
from services import geo


class GeocodingError(Exception):
    """Raised with a user-friendly message."""


_lock = threading.Lock()
_last_call = 0.0
_cache: dict[str, tuple[float, object]] = {}


def _http_get(url: str, timeout: float) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": f"CleanSpot/2.0 ({settings.GEOCODER_CONTACT})", "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:   # nosec - fixed https endpoint from settings
        return resp.read().decode("utf-8")


def _get_json(path: str, params: dict):
    global _last_call
    if settings.GEOCODER == "off":
        raise GeocodingError("Address search is switched off on this server. Place the pin on the map instead.")
    url = f"{settings.GEOCODER_URL.rstrip('/')}/{path}?{urllib.parse.urlencode(params)}"
    with _lock:                                              # one request at a time, at most one per second
        wait = settings.GEOCODER_MIN_INTERVAL_S - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        try:
            raw = _http_get(url, settings.GEOCODER_TIMEOUT_S)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise GeocodingError("Address search could not be reached. Place the pin on the map or enter coordinates instead.") from exc
        finally:
            _last_call = time.monotonic()
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise GeocodingError("The address service returned an unexpected answer. Please try again.") from exc


def _cached(key: str):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < settings.GEOCODER_CACHE_MINUTES * 60:
        return hit[1]
    return None


def short_label(display_name: str, parts: int = 3) -> str:
    return ", ".join(p.strip() for p in display_name.split(",")[:parts])[:120]


def search(query: str, limit: int = 5) -> list[dict]:
    """Return up to `limit` matches inside the pilot area: [{label, short, lat, lon}]."""
    q = " ".join((query or "").split())
    if len(q) < 4:
        raise GeocodingError("Type a few more characters, for example a street, landmark and area.")
    if len(q) > 200:
        raise GeocodingError("That address is too long.")
    key = "s:" + q.lower()
    hit = _cached(key)
    if hit is not None:
        return hit
    lat_min, lat_max, lon_min, lon_max = settings.BBOX
    params = {"q": q, "format": "jsonv2", "limit": limit, "dedupe": 1, "bounded": 1,
              "viewbox": f"{lon_min},{lat_max},{lon_max},{lat_min}"}
    if settings.GEOCODER_COUNTRY:
        params["countrycodes"] = settings.GEOCODER_COUNTRY
    data = _get_json("search", params)
    out = []
    for item in data if isinstance(data, list) else []:
        try:
            lat, lon = float(item["lat"]), float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if geo.in_bbox(lat, lon, settings.BBOX):
            name = str(item.get("display_name", ""))
            out.append({"label": name, "short": short_label(name), "lat": lat, "lon": lon})
    _cache[key] = (time.time(), out)
    return out


def reverse(lat: float, lon: float) -> str | None:
    """Best-effort street name for a pin. Returns None on any problem (never raises)."""
    key = f"r:{lat:.5f},{lon:.5f}"
    hit = _cached(key)
    if hit is not None:
        return hit or None
    try:
        data = _get_json("reverse", {"lat": f"{lat:.6f}", "lon": f"{lon:.6f}", "format": "jsonv2", "zoom": 17})
        name = short_label(str(data.get("display_name", ""))) if isinstance(data, dict) else ""
    except GeocodingError:
        return None
    _cache[key] = (time.time(), name)
    return name or None
