"""Illustrative observations for the dashboard's sample mode."""

import math
from datetime import datetime, timedelta, timezone

from weather.__main__ import DEFAULT_ADDRESS


def sample_weather(hours):
    end = datetime(2026, 12, 3, 15, tzinfo=timezone.utc)
    times = [end - timedelta(hours=hours - i) for i in range(hours + 1)]
    history = {key: [] for key in (
        "temp_dry", "humidity", "wind_speed", "wind_max", "wind_dir",
        "precip_past1h", "radia_glob", "snow_depth_man",
    )}
    for i, time in enumerate(times):
        daylight = max(0, math.sin((time.hour - 7) * math.pi / 8)) if 7 <= time.hour <= 15 else 0
        wind = 4.2 + math.sin(i / 2.8) * 1.4 + math.cos(i / 1.3) * .5
        values = {
            "temp_dry": 3.5 + 2.6 * daylight + math.sin(i / 4) * .7,
            "humidity": 88 - 13 * daylight + math.sin(i / 3) * 3,
            "wind_speed": wind,
            "wind_max": wind * 1.65,
            "wind_dir": (245 + i * 4) % 360,
            "precip_past1h": max(0, math.sin(i / 4) - .45) * 2,
            "radia_glob": daylight * 135,
        }
        for key, value in values.items():
            history[key].append([time.isoformat(), round(value, 1)])
    return {
        "address": DEFAULT_ADDRESS,
        "station": {"id": None, "name": "Aalborg sample station", "distance_km": None},
        "history": history,
        "observations": {
            key: {"observed": points[-1][0], "value": points[-1][1]}
            if points else {"observed": None, "value": None}
            for key, points in history.items()
        },
    }
