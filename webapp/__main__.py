"""Run the weather web app with Python's development HTTP server."""

import argparse
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from weather.__main__ import DEFAULT_ADDRESS, fetch_weather


WINDOWS = {6: "Past 6 hours", 24: "Past 24 hours", 48: "Past 48 hours", 168: "Past 7 days"}
METRICS = {
    "temp_dry": ("Temperature", "°C"),
    "humidity": ("Humidity", "%"),
    "wind_speed": ("Wind speed", "m/s"),
    "wind_max": ("Maximum wind", "m/s"),
    "wind_dir": ("Wind direction", "°"),
    "precip_past1h": ("Hourly precipitation", "mm"),
    "radia_glob": ("Solar radiation", "W/m²"),
    "snow_depth_man": ("Snow depth", ""),
}
COPENHAGEN = ZoneInfo("Europe/Copenhagen")
STYLESHEET = Path(__file__).with_name("style.css")


def reading_card(parameter, observation):
    label, unit = METRICS[parameter]
    value = observation["value"]
    observed = observation["observed"]
    if value is None or observed is None:
        return f'<article><h3>{label}</h3><p class="missing">No reading in this period</p></article>'
    local_time = datetime.fromisoformat(observed.replace("Z", "+00:00")).astimezone(COPENHAGEN)
    display_time = local_time.strftime("%d %b %Y · %H:%M %Z")
    return f"""<article>
      <h3>{label}</h3>
      <p class="reading">{escape(str(value))} <small>{unit}</small></p>
      <time datetime="{escape(observed)}">{display_time}</time>
    </article>"""


def render_page(address, hours, result=None, error=None):
    options = "".join(
        f'<option value="{window}"{" selected" if window == hours else ""}>{label}</option>'
        for window, label in WINDOWS.items()
    )
    panel = ""
    if error:
        panel = f'<p class="notice error" role="alert">{escape(error)}</p>'
    elif result:
        station = result["station"]
        cards = "".join(
            reading_card(parameter, observation)
            for parameter, observation in result["observations"].items()
        )
        panel = f"""<section class="results" aria-labelledby="results-title">
          <div class="station">
            <div><h2 id="results-title">{escape(station["name"])}</h2>
            <p>{escape(result["address"])}</p></div>
            <p class="distance">{station["distance_km"]:.2f} km from address</p>
          </div>
          <div class="cards">{cards}</div>
        </section>"""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Weather observations</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <main>
    <header>
      <p class="source">DMI weather data</p>
      <h1>Weather observations</h1>
      <p>Find the latest measurements from the nearest active DMI station.</p>
    </header>
    <form method="get" action="/">
      <label class="address">Address
        <input name="address" value="{escape(address)}" required maxlength="200" autocomplete="street-address">
      </label>
      <label>Lookback period<select name="hours">{options}</select></label>
      <button type="submit">Find observations</button>
    </form>
    {panel}
  </main>
</body>
</html>"""


class WeatherHandler(BaseHTTPRequestHandler):
    def send_content(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        target = urlsplit(self.path)
        if target.path == "/style.css":
            self.send_content(200, "text/css; charset=utf-8", STYLESHEET.read_bytes())
            return
        if target.path != "/":
            self.send_error(404)
            return
        query = parse_qs(target.query, keep_blank_values=True)
        address = query.get("address", [DEFAULT_ADDRESS])[0].strip()
        hours = 24
        status = 200
        result = error = None
        if query:
            window = query.get("hours", ["24"])[0]
            supported = {str(value): value for value in WINDOWS}
            if not address or len(address) > 200 or window not in supported:
                status = 400
                error = "Enter an address and select a lookback period."
            else:
                hours = supported[window]
                try:
                    result = fetch_weather(address, hours)
                except (URLError, TimeoutError, KeyError) as exc:
                    self.log_error("Weather provider request failed: %s", exc)
                    status = 502
                    error = "A weather or address provider is unavailable. Try again when API access is restored."
                except ValueError as exc:
                    status = 400
                    error = str(exc)
        self.send_content(status, "text/html; charset=utf-8",
                           render_page(address, hours, result, error).encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()
    with ThreadingHTTPServer((args.host, args.port), WeatherHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
