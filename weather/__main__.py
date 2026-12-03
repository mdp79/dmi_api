"""Fetch the latest DMI observation per parameter at the closest station."""

import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from urllib.error import URLError
from urllib.parse import urlencode, urljoin
from urllib.request import urlopen


from dataforsyningen.address import resolve_address

DMI_API = "https://opendataapi.dmi.dk/v2/metObs/collections"
DEFAULT_ADDRESS = "Sofiendalsvej 60, 9200 Aalborg SV"
PARAMETERS = {
    "temp_dry": "air temperature",
    "humidity": "relative humidity",
    "wind_speed": "wind speed",
    "wind_max": "maximum wind speed",
    "wind_dir": "wind direction",
    "precip_past1h": "precipitation in the preceding hour",
    "radia_glob": "global solar radiation",
    "snow_depth_man": "manual snow depth",
}


def get_json(url, **params):
    if params:
        url = f"{url}?{urlencode(params)}"
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def features(collection, **params):
    url = f"{DMI_API}/{collection}/items?{urlencode(params)}"
    while url:
        page = get_json(url)
        yield from page["features"]
        next_link = next((link["href"] for link in page.get("links", [])
                          if link["rel"] == "next"), None)
        url = urljoin(url, next_link) if next_link else None


def distance_km(origin, destination):
    lon1, lat1 = map(math.radians, origin)
    lon2, lat2 = map(math.radians, destination)
    haversine = (math.sin((lat2 - lat1) / 2) ** 2
                 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(min(1, math.sqrt(haversine)))


def nearest_station(coordinates):
    stations = (
        (distance_km(coordinates, feature["geometry"]["coordinates"]), feature["properties"])
        for feature in features("station", limit=1000)
        if feature.get("geometry")
        and str(feature["properties"].get("status", "")).lower() == "active"
    )
    closest = min(stations, key=lambda candidate: candidate[0], default=None)
    if closest is None:
        raise ValueError("DMI returned no active stations with coordinates.")
    return closest


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fetch_weather(address, hours, *, include_history=False):
    label, coordinates = resolve_address(address)
    distance, station = nearest_station(coordinates)
    return station_weather(station, hours, address=label, coordinates=coordinates,
                           distance=distance, include_history=include_history)


def station_weather(station, hours, *, address=None, coordinates=None, distance=None,
                    include_history=False):
    end = datetime.now(timezone.utc).replace(microsecond=0)
    start = end - timedelta(hours=hours)
    observations = {}
    history = {}
    for parameter, name in PARAMETERS.items():
        rows = (
            feature["properties"]
            for feature in features(
                "observation", stationId=station["stationId"], parameterId=parameter,
                datetime=f"{start.isoformat()}/{end.isoformat()}", limit=1000,
            )
            if feature["properties"].get("value") is not None
        )
        if include_history:
            series = sorted(rows, key=lambda row: timestamp(row["observed"]))
            history[parameter] = [
                [row["observed"], row["value"]] for row in series
            ]
            latest = series[-1] if series else None
        else:
            latest = max(rows, key=lambda row: timestamp(row["observed"]), default=None)
        observations[parameter] = {
            "description": name,
            "value": latest["value"] if latest else None,
            "observed": latest["observed"] if latest else None,
        }
    return {
        "address": address,
        "coordinates": coordinates,
        "station": {
            "id": station["stationId"],
            "name": station["name"],
            "distance_km": round(distance, 2) if distance is not None else None,
        },
        "window_hours": hours,
        "observations": observations,
        **({"history": history} if include_history else {}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", default=DEFAULT_ADDRESS)
    parser.add_argument("--hours", type=int, default=24)
    args = parser.parse_args()
    if args.hours < 1:
        parser.error("--hours must be at least 1")
    try:
        result = fetch_weather(args.address, args.hours)
    except (URLError, TimeoutError, ValueError, KeyError) as error:
        print(f"Weather lookup failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if any(row["observed"] for row in result["observations"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
