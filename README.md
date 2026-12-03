# DMI weather lookup

Run with Python 3.10 or later. The script uses the Python standard library.

```sh
python3 -m weather
python3 -m weather --address "Sofiendalsvej 60, 9200 Aalborg SV" --hours 48
```

`weather/` contains the DMI client and command-line entry point.
`dataforsyningen/` handles Danish address lookup.

The script geocodes the address using Dataforsyningen, ranks active DMI
stations by straight-line distance, and prints the latest observation per
parameter within the requested time window as JSON. Coordinates are
longitude followed by latitude. Each value carries its observation time.
A missing measurement is represented by null. The command exits with
status 1 if the lookup fails or the station has no observations for any
requested parameter in the window.

The closest station is used for all parameters. Coverage varies by station
and by parameter. Hourly precipitation may include melted snow and does
not identify precipitation type. Solar radiation measures irradiance,
and snow depth measures snow on the ground.

Network access is required for `api.dataforsyningen.dk` and
`opendataapi.dmi.dk`.

```sh
python3 -B -m unittest -v
```

## Web app

Run the development server from the repository root and open
`http://127.0.0.1:3000` in your browser.

```sh
python3 -m webapp
```

The dashboard opens with clearly labeled sample observations for Sofiendalsvej
60. Select **Find observations** to request measured data from the nearest
active DMI station for the entered address. Choose a lookback period and
open a metric under **Observation history**. **View readings** shows the
underlying timestamped values. Timestamps use Denmark's local time.

Live lookups require outbound access to both API hosts listed above.

If address lookup rejects the default Aalborg address, the dashboard queries
Flyvestation Ålborg (DMI station 06030) directly and labels that fallback.

## Site map

Open **Site map** from the weather dashboard. Enter an address or supply both
WGS84 coordinates (longitude and latitude). The coordinate fields take
precedence. The terrain and cadastral layers are requested over the same
site extent, with transparent cadastral boundaries drawn above the terrain.

Configure the service paths and layer identifiers from Dataforsyningen's
WMS GetCapabilities documents before starting the app:

- `DATAFORSYNINGEN_CADASTRE_SERVICE` and `DATAFORSYNINGEN_CADASTRE_LAYER`
- `DATAFORSYNINGEN_DHM_SERVICE` and `DATAFORSYNINGEN_DHM_LAYER`
- `DATAFORSYNINGEN_TOKEN` through secure environment configuration if the WMS
  services require a token.

Service values are path names at `api.dataforsyningen.dk`. Layer values are
the exact WMS layer names. Choose layers with PNG and EPSG:4326 support.
Use a DHM terrain or hillshade layer for the background. WMS supplies a
rendered map, so elevation values and official parcel identifiers would
need separate data endpoints for analysis or building joins.
