import json

import pytest

from config import settings
from services import geocoding

LAT, LON = settings.MAP_CENTER


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    geocoding._cache.clear()
    monkeypatch.setattr(settings, "GEOCODER", "nominatim")
    monkeypatch.setattr(settings, "GEOCODER_MIN_INTERVAL_S", 0.0)


def _fake(payload, calls=None):
    def f(url, timeout):
        if calls is not None:
            calls.append(url)
        return json.dumps(payload)
    return f


def test_search_returns_matches_inside_area_only(monkeypatch):
    payload = [{"lat": str(LAT), "lon": str(LON), "display_name": "Gate 2, Central Market, Karol Bagh, Delhi, India"},
               {"lat": "10.0", "lon": "10.0", "display_name": "Far away place"},
               {"lat": "bad", "lon": "x", "display_name": "Broken"}]
    monkeypatch.setattr(geocoding, "_http_get", _fake(payload))
    res = geocoding.search("Gate 2 Central Market")
    assert len(res) == 1 and res[0]["short"] == "Gate 2, Central Market, Karol Bagh" and abs(res[0]["lat"] - LAT) < 1e-9


def test_request_is_bounded_to_pilot_area_and_cached(monkeypatch):
    calls = []
    monkeypatch.setattr(geocoding, "_http_get", _fake([], calls))
    geocoding.search("Central Market gate")
    geocoding.search("  central   market gate ")        # same query after normalising -> served from cache
    assert len(calls) == 1 and "bounded=1" in calls[0] and "viewbox=" in calls[0] and "format=jsonv2" in calls[0]


def test_validation_and_friendly_errors(monkeypatch):
    with pytest.raises(geocoding.GeocodingError):
        geocoding.search("ab")
    with pytest.raises(geocoding.GeocodingError):
        geocoding.search("x" * 300)
    import urllib.error
    def boom(url, timeout):
        raise urllib.error.URLError("no internet")
    monkeypatch.setattr(geocoding, "_http_get", boom)
    with pytest.raises(geocoding.GeocodingError) as e:
        geocoding.search("Central Market gate")
    assert "map" in str(e.value).lower()


def test_garbage_response_is_handled(monkeypatch):
    monkeypatch.setattr(geocoding, "_http_get", lambda u, t: "<html>not json</html>")
    with pytest.raises(geocoding.GeocodingError):
        geocoding.search("Central Market gate")


def test_switched_off(monkeypatch):
    monkeypatch.setattr(settings, "GEOCODER", "off")
    with pytest.raises(geocoding.GeocodingError):
        geocoding.search("Central Market gate")
    assert geocoding.reverse(LAT, LON) is None


def test_reverse_is_best_effort(monkeypatch):
    monkeypatch.setattr(geocoding, "_http_get", _fake({"display_name": "Main Road, Karol Bagh, Delhi, India"}))
    assert geocoding.reverse(LAT, LON) == "Main Road, Karol Bagh, Delhi"
    geocoding._cache.clear()
    monkeypatch.setattr(geocoding, "_http_get", lambda u, t: (_ for _ in ()).throw(OSError("down")))
    assert geocoding.reverse(LAT, LON) is None
