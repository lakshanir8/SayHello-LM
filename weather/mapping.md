# Weather mapping

One server step turns a provider payload into a neutral observation `{sky, tempC, humidity, windKph, aqi}`, then into one tag.
Code: `weather/server/mapping.js`. Tags are the `weather_*` situations in `grammar/tags.json` (`rain` -> `weather_rain`).

## Provider -> sky

| Provider | Field | sky |
|---|---|---|
| openmeteo | `current.weather_code` (WMO) | 0-1 clear, 2 partly, 3 cloudy, 45/48 fog, 51-57 drizzle, 61-67 and 80-82 rain, 71-77 and 85-86 snow, 95-99 storm |
| metno | `next_1_hours.summary.symbol_code` (`_day/_night` removed) | contains `thunder` storm; contains `snow` snow; `lightrain*` and `lightsleet*` drizzle; other `rain`/`sleet` rain; `fog` fog; `clearsky`/`fair` clear; `partlycloudy` partly; `cloudy` cloudy |
| weatherapi | `current.condition.code` | table in `WA` in mapping.js, built from https://www.weatherapi.com/docs/weather_conditions.json (read 2026-12-04). 1087 and 12xx "with thunder" storm; haze, dust, smoke, smog codes smog |
| openweathermap | `weather[0].id` | 2xx and 781 storm, 3xx drizzle, 5xx rain, 6xx snow, 701/741 fog, 711/721/731/751/761/762 smog, 800 clear, 801-802 partly, 803-804 cloudy |

Units: MET and OpenWeather wind is m/s and is converted to km/h (x 3.6). Open-Meteo is requested with `wind_speed_unit=kmh`.

Judgment calls (documented defaults, not provider rules): MET `lightrain` maps to drizzle; sleet maps to rain (MET and WeatherAPI) or snow only when the code says snow.
`smoggy` also needs an AQI number. Only WeatherAPI is asked for it (`aqi=yes`, `us-epa-index`, band 4 = 151 counts as 150+). Without an AQI, smoggy only comes from haze/smoke/dust/smog condition codes.

## Tag precedence (highest first)

storm, heatwave, snow, smoggy, rain, drizzle, fog, windy, hot, cold, humid, pleasant, clear, cloudy, else null (no weather greeting).

## Thresholds (starting defaults from the task, configurable)

hotC 35 (>=), heatwaveC 40 (>=), coldC 10 (<=), humid: RH >= 80 and temp >= 28, windy: wind > 30 km/h, pleasant: sky clear or partly cloudy, 20-30 C inclusive, RH < 70, wind < 20 km/h, smoggyAqi 150 (>=).
A missing value skips every tag that needs it. Boundary tests: 35 / 34.9 C, 10 / 10.1 C, RH 80 / 79 at 28 C, wind 30 / 30.1 km/h, missing humidity, missing wind.
The thresholds suit warm, humid climates. Tune them per region.
