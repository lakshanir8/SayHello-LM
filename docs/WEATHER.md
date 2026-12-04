# Weather module

The greeting model never sees raw weather. A small server turns live weather into one `weather_*` tag, and the app asks for a greeting with that tag.

**These greetings are not weather alerts. They do not replace official warnings.** Severe tags (storm, heatwave, smoggy) get the plain tone only and no advice beyond "take care" or "stay hydrated".

## Providers (terms read 2026-12-04)

| Provider | Free-tier terms that matter | Attribution | Key | Source page |
|---|---|---|---|---|
| MET Norway `metno` | Identifying `User-Agent` with app name and contact. Do not use the name or logo of Yr. Coordinates at most 4 decimals (5+ returns 403). Honour `Expires` and `If-Modified-Since`. Under 20 requests/s. Back off on 429. Log 203 (deprecated version). Use a proxy for apps. CC BY 4.0. | "Weather data from MET Norway" (CC BY 4.0) | none | https://api.met.no/doc/TermsOfService (last revised 2026-11-05) |
| Open-Meteo `openmeteo` | Free API is **non-commercial only**. Under 10,000 calls/day, 5,000/hour, 600/min. Commercial use needs a paid plan. | CC BY 4.0, "Weather data by Open-Meteo.com" | none | https://open-meteo.com/en/terms |
| WeatherAPI `weatherapi` | Free: 100K calls/month, 3-day forecast, "free covers light use, including commercial apps". Cache current conditions at most 60 min, forecast at most 24 h. | Free users must credit WeatherAPI.com by name or logo | server env `WEATHERAPI_KEY` | https://www.weatherapi.com/pricing.aspx and https://www.weatherapi.com/terms.aspx |
| OpenWeatherMap `openweathermap` (optional) | Free: 1,000 calls/day on One Call, up to 1M/month | **Not read.** Check https://openweathermap.org/api before use. | server env `OPENWEATHERMAP_KEY` | https://openweathermap.org/price |

Condition code lists read: https://open-meteo.com/en/docs (WMO), https://www.weatherapi.com/docs/weather_conditions.json, https://openweathermap.org/weather-conditions, https://raw.githubusercontent.com/metno/weathericons/main/weather/legend.csv.
The exact current OpenWeatherMap endpoint used (`/data/2.5/weather`) and its field names are from memory of the public API and were **not** checked against a live page. Treat that provider as untested.

Licence guard: `commercial: true` (the example default) removes `openmeteo` at start-up. If no provider is left the proxy refuses to start. Set `"commercial": false` or env `COMMERCIAL=false` only for non-commercial use.
Not checked: India's IMD APIs.

## Run

```
cp weather/config.example.json weather/config.json     # edit providers / commercial
export WEATHER_UA="SayHello/1.0 you@yourdomain.example"   # real contact, required for metno
export WEATHERAPI_KEY=...                                # server only
node weather/server/server.js                            # GET /weather?lat=..&lon=..
```
`.env.example` lists the variables. Keys are read from the environment only. The clients never hold a key and never call a provider. MET Norway asks apps and browsers to go through a proxy, and non-simple CORS requests are not supported by MET, so clients must not call it directly.

Response: `{tag, tempC, humidity, source, attribution, fetchedAt, stale}`. Show `attribution` where weather data is used.

Behaviour: tries providers in order, fails over on error, backs off a provider for 5 min after 429, caches by rounded location for `cacheTtlMinutes` (WeatherAPI capped at 60 min, MET follows `Expires`), serves a stale answer up to `staleMaxMinutes` when every provider fails, else 503.
Clients: 3 s timeout, cache 45 min, use a stale tag up to 3 h, else no weather greeting. The home screen reads the cache and never waits on the network. Chance 0.33, severe 0.6.

## Privacy

Location is opt-in. Clients send coordinates rounded to 1 decimal (about 11 km). The proxy rounds again (`coordinateDecimals`) and caches on the rounded key. The proxy code logs no coordinates or IPs; if you put a reverse proxy in front, turn off its access logs for `/weather` or strip query strings. `{city}` only with opt-in.

## Call volume

One provider call per rounded location per TTL. 100 locations x 24 calls/day (60 min TTL) x 30 days = 72,000 calls/month. That is under WeatherAPI's 100,000/month and far under Open-Meteo's 10,000/day (2,400/day). Coarser rounding makes many users share one key and cuts this a lot.

## Holidays

`weather/holidays.example.json` has `dates_pending: true` and no dates. Festival dates were not verified against an official calendar and are never stored in the model or grammar.

## Tests

`node tests/test_weather.mjs` (proxy, guard, UA, TTL with fake clock, failover, rounding, client), `python3 tests/test_weather_mapping.py` (fixtures vs `weather/tests/expected.json`), Kotlin client: `kotlinc weather/client/kotlin/Weather.kt weather/client/kotlin/WeatherMain.kt -include-runtime -d w.jar && java -cp w.jar sayhello.weather.WeatherMainKt`. No test makes a network call. Fixtures are built from documented shapes, not live recordings (see `weather/fixtures/README.md`).
Mapping lives only on the server (Node), so JS and Python tests share one mapping and the Kotlin client has no mapping to test.
