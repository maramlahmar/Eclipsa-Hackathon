# Data source: NASA POWER

## Provider

NASA POWER (Prediction Of Worldwide Energy Resources), NASA Langley Research
Center.

- Documentation: https://power.larc.nasa.gov/docs/services/api/
- Hourly API documentation: https://power.larc.nasa.gov/docs/services/api/temporal/hourly/
- Parameter dictionary: https://power.larc.nasa.gov/parameters/

## Service used

```
GET https://power.larc.nasa.gov/api/temporal/hourly/point
```

Standard public requests do **not** require an API key.

### Request parameters

| Parameter | Value |
| --- | --- |
| `parameters` | `T2M,RH2M,WS10M,WD10M,PRECTOTCORR` |
| `community` | `RE` |
| `longitude` | dynamic |
| `latitude` | dynamic |
| `start` | dynamic `YYYYMMDD` |
| `end` | dynamic `YYYYMMDD` |
| `format` | `JSON` |
| `time-standard` | `UTC` |

### Returned variables

| NASA POWER parameter | Meaning | API unit | Normalised unit |
| --- | --- | --- | --- |
| `T2M` | Temperature at 2 metres | `C` | °C |
| `RH2M` | Relative humidity at 2 metres | `%` | % |
| `WS10M` | Wind speed at 10 metres | `m/s` | m/s |
| `WD10M` | Wind direction at 10 metres | `Degrees` | degrees |
| `PRECTOTCORR` | Corrected precipitation | `mm/hour` | mm/hour |

`WD10M` is the direction the wind comes **from** (meteorological convention).

## Temporal nature

- NASA POWER hourly meteorology is a **historical/reanalysis/assimilation
  estimate**, not a direct local weather-station measurement.
- Hourly data is available from **2001-01-01** to near real time.
- The hourly timestamp represents the **start of the hour** in UTC.
- Meteorological parameters typically have a **2–3 day processing delay**.
  Solar parameters have a longer delay (5–7 days) but are not used here.
- The API's JSON response includes a `header.fill_value` (normally `-999.0`)
  for missing values.

## What this source is not

NASA POWER is **not a future weather forecast service** through this endpoint.
The latest available timestamps are recent historical estimates, not live
current weather. Historical values must not be used as a substitute for a
future wind forecast or as live mission telemetry.

## Attribution and terms

Consult NASA POWER for current terms, attribution guidance and usage
conditions: https://power.larc.nasa.gov/
