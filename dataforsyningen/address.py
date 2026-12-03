"""Resolve Danish street addresses through Dataforsyningen."""

import json
import os
from urllib.parse import urlencode
from urllib.request import urlopen


ADDRESS_API = "https://api.dataforsyningen.dk/adresser"


def resolve_address(query):
    params = {"q": query, "per_side": 2}
    token = os.environ.get("DATAFORSYNINGEN_TOKEN")
    if token:
        params["token"] = token
    with urlopen(f"{ADDRESS_API}?{urlencode(params)}", timeout=20) as response:
        matches = json.load(response)
    if len(matches) != 1:
        raise ValueError(f"Expected one address for {query!r} (found {len(matches)}). "
                         "Use the street, house number, postcode and town.")
    match = matches[0]
    return match["adressebetegnelse"], match["adgangsadresse"]["adgangspunkt"]["koordinater"]
