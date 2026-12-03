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

The form starts with Sofiendalsvej 60. Choose a lookback period and submit
to see the station, straight-line distance, and latest observation for each
parameter. Observation timestamps use Denmark's local time.
