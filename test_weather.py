import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from dataforsyningen import address
from weather import __main__ as weather


def station(station_id, status, coordinates):
    return {
        "properties": {"stationId": station_id, "status": status, "name": station_id},
        "geometry": {"type": "Point", "coordinates": coordinates},
    }


class WeatherTest(unittest.TestCase):
    def test_cli_uses_nearest_active_station_and_paginates_observations(self):
        def api_response(url, **params):
            parsed = urlsplit(url)
            query = parse_qs(parsed.query)
            if parsed.path.endswith("/station/items"):
                return {"features": [
                    station("closed", "Inactive", [9.9, 57.0]),
                    station("far", "Active", [9.9, 57.4]),
                    station("near", "Active", [9.9, 57.05]),
                ]}
            self.assertTrue(parsed.path.endswith("/observation/items"))
            self.assertEqual(query["stationId"], ["near"])
            if query["parameterId"] != ["humidity"]:
                return {"features": []}
            if "offset" in query:
                return {"features": [
                    {"properties": {"value": 82, "observed": "2026-12-03T08:00:00Z"}},
                    {"properties": {"value": None, "observed": "2026-12-03T09:00:00Z"}},
                ]}
            return {
                "features": [
                    {"properties": {"value": 78, "observed": "2026-12-03T07:00:00Z"}},
                ],
                "links": [{"rel": "next", "href": "?" + parsed.query + "&offset=1"}],
            }

        def address_response(url, *, timeout):
            parsed = urlsplit(url)
            self.assertEqual(parsed.hostname, "api.dataforsyningen.dk")
            self.assertEqual(parse_qs(parsed.query)["q"], [weather.DEFAULT_ADDRESS])
            return io.StringIO(json.dumps([{
                "adressebetegnelse": weather.DEFAULT_ADDRESS,
                "adgangsadresse": {"adgangspunkt": {"koordinater": [9.9, 57.0]}},
            }]))

        output = io.StringIO()
        with (patch.object(weather, "get_json", side_effect=api_response),
              patch.object(address, "urlopen", side_effect=address_response),
              patch("sys.argv", ["weather.py"]), redirect_stdout(output)):
            self.assertEqual(weather.main(), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["station"]["id"], "near")
        self.assertAlmostEqual(result["station"]["distance_km"], 5.56)
        self.assertEqual(result["observations"]["humidity"]["value"], 82)
        self.assertIsNone(result["observations"]["snow_depth_man"]["value"])

    def test_ambiguous_address_is_rejected(self):
        with patch.object(address, "urlopen", return_value=io.StringIO("[{}, {}]")):
            with self.assertRaisesRegex(ValueError, "found 2"):
                address.resolve_address("Sofiendalsvej")


if __name__ == "__main__":
    unittest.main()
