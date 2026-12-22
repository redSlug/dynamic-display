import json
import runpy
import sys
import types
from pathlib import Path

import service.banner_maker
import service.calendar
import service.weather
from service.weather import WeatherData

SCRIPT = str(Path(__file__).resolve().parents[1] / "update_display.py")
CACHE_FILES = ["weather_34_41.json", "weather_35_40.json"]
LIVE = WeatherData("rain", "Rain", "41F", 10, True)


def run_update(monkeypatch, tmp_path, fetch):
    """Run update_display.py with fakes, and return the weather it drew."""
    drawn = []

    class FakeBannerMaker:
        def __init__(self, **kwargs):
            pass

        def replace_banner(self, weather, **kwargs):
            drawn.append(weather)

    messages = types.ModuleType("service.messages")
    messages.get_recent_user_message = lambda: ""
    monkeypatch.setitem(sys.modules, "service.messages", messages)
    monkeypatch.setattr(service.banner_maker, "BannerMaker", FakeBannerMaker)
    monkeypatch.setattr(service.calendar, "write_calendar_data", lambda: None)
    monkeypatch.setattr(service.calendar, "get_calendar_text", lambda: "")
    monkeypatch.setattr(service.weather, "get_hourly_weather", fetch)
    monkeypatch.chdir(tmp_path)
    runpy.run_path(SCRIPT, run_name="__main__")
    return drawn


def failing_fetch(endpoint):
    raise RuntimeError("weather service down")


def test_good_fetch_is_cached_per_location(monkeypatch, tmp_path):
    drawn = run_update(monkeypatch, tmp_path, lambda endpoint: LIVE)

    assert drawn == [LIVE, LIVE]
    assert sorted(path.name for path in tmp_path.iterdir()) == CACHE_FILES


def test_failed_fetch_uses_recent_cache(monkeypatch, tmp_path):
    run_update(monkeypatch, tmp_path, lambda endpoint: LIVE)

    assert run_update(monkeypatch, tmp_path, failing_fetch) == [LIVE, LIVE]


def test_failed_fetch_ignores_old_cache(monkeypatch, tmp_path):
    run_update(monkeypatch, tmp_path, lambda endpoint: LIVE)
    for name in CACHE_FILES:
        cached = json.loads((tmp_path / name).read_text())
        cached["time"] -= 1201
        (tmp_path / name).write_text(json.dumps(cached))

    drawn = run_update(monkeypatch, tmp_path, failing_fetch)

    assert [weather.summary for weather in drawn] == ["I am broken"] * 2
