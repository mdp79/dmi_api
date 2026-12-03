"""Server-rendered site map for cadastral and terrain layers."""

from concurrent.futures import ThreadPoolExecutor
from html import escape
from urllib.error import HTTPError, URLError

from dataforsyningen.address import resolve_address
from dataforsyningen.maps import LAYERS, layer_settings, map_bounds, map_image
from weather.__main__ import DEFAULT_ADDRESS


WIDTHS = (300, 600, 1200)


def load_layer(layer, bounds):
    label, _ = LAYERS[layer]
    try:
        image = map_image(layer, bounds)
    except HTTPError as error:
        status = error.code
        error.close()
        if status in {401, 403}:
            return "", f"{label}: Dataforsyningen denied access. Check the service token."
        return "", f"{label}: the map service returned HTTP {status}."
    except (URLError, TimeoutError):
        return "", f"{label}: the map service could not be reached."
    except ValueError as error:
        return "", str(error)
    image_tag = f'<img class="map-{layer}" src="data:image/png;base64,{image}" alt="{label}">'
    return image_tag, ""


def render_site(query, stylesheet):
    address = query.get("address", [DEFAULT_ADDRESS])[0].strip()
    longitude = query.get("longitude", [""])[0].strip()
    latitude = query.get("latitude", [""])[0].strip()
    width = query.get("width", ["600"])[0]
    missing = [label for key, (label, _) in LAYERS.items() if not all(layer_settings(key))]
    setup_notice = ""
    if missing:
        labels = escape(" and ".join(missing))
        setup_notice = (
            f'<p class="notice"><strong>Map access pending.</strong> Configure Dataforsyningen '
            f'credentials and WMS settings for {labels} before live imagery can load.</p>'
        )
    panel = ""
    if query:
        try:
            if width not in {str(value) for value in WIDTHS}:
                raise ValueError("Select a map width.")
            if longitude or latitude:
                try:
                    coordinates = (float(longitude), float(latitude))
                except ValueError:
                    raise ValueError("Enter both longitude and latitude as decimal degrees.") from None
                label = f"{coordinates[1]:.5f}° N, {coordinates[0]:.5f}° E"
            else:
                if not address or len(address) > 200:
                    raise ValueError("Enter a Danish address or both coordinates.")
                label, coordinates = resolve_address(address)
            bounds = map_bounds(coordinates, int(width))
        except HTTPError as error:
            status = error.code
            error.close()
            message = (
                "Dataforsyningen denied address lookup. Coordinates can set the map centre once map access is configured."
                if status in {401, 403} else f"Address lookup returned HTTP {status}."
            )
            panel = f'<p class="notice error" role="alert">{message}</p>'
        except (URLError, TimeoutError, KeyError):
            panel = '<p class="notice error" role="alert">Address lookup is unavailable.</p>'
        except ValueError as error:
            panel = f'<p class="notice error" role="alert">{escape(str(error))}</p>'
        else:
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(lambda layer: load_layer(layer, bounds), LAYERS))
            images = "".join(image for image, _ in results)
            messages = "".join(
                f'<p class="notice error" role="alert">{escape(message)}</p>'
                for _, message in results if message
            )
            map_view = f'<div class="map-stack">{images}</div>' if images else ""
            panel = f'<section><h2>{escape(label)}</h2>{map_view}{messages}</section>'
    options = "".join(
        f'<option value="{size}"{" selected" if str(size) == width else ""}>{size} m</option>'
        for size in WIDTHS
    )
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Site map</title><style>{stylesheet}</style>
</head><body><main>
<nav aria-label="Views"><a href="/">Weather</a> <a href="/site" aria-current="page">Site map</a></nav>
<header><h1>Site map</h1><p>Cadastral boundaries over Denmark’s terrain model.</p></header>
<form action="/site" method="get">
<label class="address">Address<input name="address" maxlength="200" value="{escape(address)}"></label>
<label>Longitude (optional)<input name="longitude" inputmode="decimal" value="{escape(longitude)}"></label>
<label>Latitude (optional)<input name="latitude" inputmode="decimal" value="{escape(latitude)}"></label>
<label>Map width<select name="width">{options}</select></label>
<button type="submit">Show site</button>
</form>
{setup_notice}
{panel}
</main></body></html>"""
