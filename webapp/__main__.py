"""Run the weather web app with Python's development HTTP server."""

import argparse
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from webapp.sample import sample_weather
from webapp.site import render_site
from weather.__main__ import DEFAULT_ADDRESS, fetch_weather, station_weather, timestamp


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


def live_weather(address, hours):
    try:
        return fetch_weather(address, hours, include_history=True)
    except HTTPError as exc:
        if exc.code not in {401, 403} or address.casefold() != DEFAULT_ADDRESS.casefold():
            raise
        exc.close()
        result = station_weather(
            {"stationId": "06030", "name": "Flyvestation Ålborg"},
            hours, address=address, include_history=True,
        )
        result["note"] = "Address lookup is unavailable. Showing DMI station 06030 directly."
        return result


def render_history(points, unit):
    if not points:
        return "<p>No readings for this metric in the selected period.</p>"
    readings = [(timestamp(time).astimezone(COPENHAGEN), float(value)) for time, value in points]
    first, last = readings[0][0].timestamp(), readings[-1][0].timestamp()
    low = min(value for _, value in readings)
    high = max(value for _, value in readings)
    padding = (high - low) * 0.1 or 1
    low -= padding
    high += padding

    def x(time):
        return 355 if first == last else 60 + (time.timestamp() - first) / (last - first) * 590

    def y(value):
        return 185 - (value - low) / (high - low) * 165

    grid = "".join(
        f'<line x1="60" x2="650" y1="{y(value):.2f}" y2="{y(value):.2f}" stroke="#dce9e7"/>'
        f'<text x="52" y="{y(value) + 4:.2f}" text-anchor="end">{value:.3g}</text>'
        for value in (low + (high - low) * tick / 4 for tick in range(5))
    )
    path = " ".join(f"{x(time):.2f},{y(value):.2f}" for time, value in readings)
    time_labels = (
        f'<text x="60" y="215">{readings[0][0]:%d %b %H:%M}</text>'
        f'<text x="650" y="215" text-anchor="end">{readings[-1][0]:%d %b %H:%M}</text>'
        if first != last else f'<text x="355" y="215" text-anchor="middle">{readings[0][0]:%d %b %H:%M}</text>'
    )
    rows = "".join(
        f"<tr><td>{time:%d %b %Y · %H:%M %Z}</td><td>{escape(str(value))} {unit}</td></tr>"
        for (time, _), (_, value) in zip(reversed(readings), reversed(points))
    )
    return f"""<p class="chart-summary">{len(points)} readings · Denmark time</p>
        <svg class="history-chart" viewBox="0 0 680 230" role="img" aria-label="Observations over time">
          <g fill="#416364" font-size="13">{grid}{time_labels}</g>
          <polyline points="{path}" fill="none" stroke="#176a61" stroke-width="2"/>
          <circle cx="{x(readings[-1][0]):.2f}" cy="{y(readings[-1][1]):.2f}" r="3" fill="#176a61"/>
        </svg>
        <details><summary>View readings</summary>
          <div class="table-wrap">
            <table><thead><tr><th scope="col">Time in Denmark</th><th scope="col">Value</th></tr></thead>
            <tbody>{rows}</tbody></table>
          </div>
        </details>"""


def render_page(address, hours, metric, mode, result=None, error=None):
    options = "".join(
        f'<option value="{window}"{" selected" if window == hours else ""}>{label}</option>'
        for window, label in WINDOWS.items()
    )
    panel = ""
    if error:
        panel = f'<p class="notice error" role="alert">{escape(error)}</p>'
    elif result:
        station = result["station"]
        station_info = (
            f'Station {escape(str(station["id"]))} · {station["distance_km"]:.2f} km from address'
            if station["distance_km"] is not None else
            f'Station {escape(str(station["id"]))}' if station["id"] is not None else
            "Illustrative data for Aalborg"
        )
        cards = "".join(
            reading_card(parameter, observation)
            for parameter, observation in result["observations"].items()
        )
        history_panels = "".join(
            f'<details class="metric-history" name="weather-history"{" open" if key == metric else ""}>'
            f'<summary>{label}</summary>{render_history(result["history"][key], unit)}</details>'
            for key, (label, unit) in METRICS.items()
        )
        note = f'<p class="notice">{escape(result["note"])}</p>' if result.get("note") else ""
        panel = f"""<section class="results" aria-labelledby="results-title">
          <div class="station">
            <div><h2 id="results-title">{escape(station["name"])}</h2>
            <p>{escape(result["address"])}</p></div>
            <p class="distance">{station_info}</p>
          </div>
          {note}
          <div class="history">
            <h2>Observation history</h2>
            {history_panels}
          </div>
          <h2 class="latest-title">Latest readings</h2>
          <div class="cards">{cards}</div>
        </section>"""
    mode_label = "Sample data" if mode == "sample" else "Live DMI lookup"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Weather observations</title>
  <style>{STYLESHEET.read_text(encoding="utf-8")}</style>
</head>
<body>
  <main>
    <nav aria-label="Views"><a href="/" aria-current="page">Weather</a> <a href="/site">Site map</a></nav>
    <header>
      <p class="source">{mode_label}</p>
      <h1>Weather observations</h1>
      <p>Explore measured weather near an address in Denmark.</p>
    </header>
    <form method="get" action="/">
      <label class="address">Address
        <input name="address" value="{escape(address)}" required maxlength="200" autocomplete="street-address">
      </label>
      <label>Lookback period<select name="hours">{options}</select></label>
      <button type="submit" name="mode" value="live">Find observations</button>
      <button class="sample-link" type="submit" name="mode" value="sample" formnovalidate>Explore sample</button>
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
        assets = {"/style.css": "text/css"}
        if target.path in assets:
            asset = STYLESHEET.with_name(target.path[1:])
            self.send_content(200, f"{assets[target.path]}; charset=utf-8", asset.read_bytes())
            return
        if target.path == "/site":
            query = parse_qs(target.query, keep_blank_values=True)
            page = render_site(query, STYLESHEET.read_text(encoding="utf-8"))
            self.send_content(200, "text/html; charset=utf-8", page.encode("utf-8"))
            return
        if target.path != "/":
            self.send_error(404)
            return
        query = parse_qs(target.query, keep_blank_values=True)
        address = query.get("address", [DEFAULT_ADDRESS])[0].strip()
        hours = 24
        mode = query.get("mode", ["live" if query else "sample"])[0]
        if mode not in {"live", "sample"}:
            self.send_error(400)
            return
        metric = query.get("metric", ["temp_dry"])[0]
        if metric not in METRICS:
            metric = "temp_dry"
        status = 200
        result = error = None
        window = query.get("hours", ["24"])[0]
        supported = {str(value): value for value in WINDOWS}
        if window not in supported or (mode == "live" and (not address or len(address) > 200)):
            status = 400
            error = "Enter an address and select a lookback period."
        else:
            hours = supported[window]
            if mode == "sample":
                address = DEFAULT_ADDRESS
                result = sample_weather(hours)
            else:
                try:
                    result = live_weather(address, hours)
                except (URLError, TimeoutError, KeyError) as exc:
                    self.log_error("Weather provider request failed: %s", exc)
                    error = "The live lookup is unavailable. Try again later or explore the sample."
                except ValueError as exc:
                    status = 400
                    error = str(exc)
        page = render_page(address, hours, metric, mode, result, error)
        self.send_content(status, "text/html; charset=utf-8", page.encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()
    with ThreadingHTTPServer((args.host, args.port), WeatherHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
