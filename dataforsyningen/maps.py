"""Draw Dataforsyningen map layers over a shared WMS extent."""

import base64
import math
import os
from urllib.parse import quote, urlencode
from urllib.request import urlopen


HOST = "https://api.dataforsyningen.dk"
MAP_SIZE = 700
LAYERS = {
    "terrain": ("DHM terrain", "DHM"),
    "cadastre": ("Cadastral boundaries", "CADASTRE"),
}


def map_bounds(coordinates, width_metres):
    """Approximate a square ground extent in EPSG:4326 for a small Danish site."""
    longitude, latitude = coordinates
    if not (7 <= longitude <= 16 and 54 <= latitude <= 58):
        raise ValueError("Enter longitude and latitude within Denmark.")
    half_height = math.degrees(width_metres / (2 * 6_371_000))
    half_width = half_height / math.cos(math.radians(latitude))
    return (longitude - half_width, latitude - half_height,
            longitude + half_width, latitude + half_height)


def layer_settings(layer):
    _, prefix = LAYERS[layer]
    return (os.environ.get(f"DATAFORSYNINGEN_{prefix}_SERVICE"),
            os.environ.get(f"DATAFORSYNINGEN_{prefix}_LAYER"))


def map_image(layer, bounds):
    service, name = layer_settings(layer)
    if not service or not name:
        raise ValueError(f"Configure the {LAYERS[layer][0]} WMS service and layer.")
    params = {
        "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetMap",
        "LAYERS": name, "STYLES": "", "SRS": "EPSG:4326",
        "BBOX": ",".join(f"{coordinate:.8f}" for coordinate in bounds),
        "WIDTH": MAP_SIZE, "HEIGHT": MAP_SIZE, "FORMAT": "image/png",
        "TRANSPARENT": "TRUE",
    }
    token = os.environ.get("DATAFORSYNINGEN_TOKEN")
    if token:
        params["token"] = token
    url = f"{HOST}/{quote(service, safe='')}?{urlencode(params)}"
    with urlopen(url, timeout=10) as response:
        image = response.read(4_000_001)
        if (response.headers.get_content_type() != "image/png"
                or not image.startswith(b"\x89PNG\r\n\x1a\n") or len(image) > 4_000_000):
            raise ValueError("The map service did not return a usable PNG.")
    return base64.b64encode(image).decode("ascii")
