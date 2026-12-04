'use strict';
// Provider payload -> neutral observation -> one weather_* tag. Pure functions, no I/O.
const DEFAULT_TH = {
  hotC: 35, heatwaveC: 40, coldC: 10, humidPercent: 80, humidMinC: 28, windyKmh: 30,
  pleasantMinC: 20, pleasantMaxC: 30, pleasantMaxHumidity: 70, pleasantMaxWindKmh: 20, smoggyAqi: 150,
};
const PRECEDENCE = ['storm','heatwave','snow','smoggy','rain','drizzle','fog','windy','hot','cold','humid','pleasant','clear','cloudy'];

// obs: {sky, tempC, humidity, windKph, aqi}. Any value may be null: tags that need it are skipped, never guessed.
// sky is one of: storm snow smog rain drizzle fog clear partly cloudy | null
// Comparisons: heatwave/hot/humid use >=, cold uses <=, windy uses > (spec: "above"),
// pleasant humidity and wind are strict "below"; pleasant temperature range is inclusive.
function classify(obs, th) {
  th = Object.assign({}, DEFAULT_TH, th || {});
  const { sky, tempC, humidity, windKph, aqi } = obs;
  const has = (v) => typeof v === 'number' && isFinite(v);
  const c = new Set();
  if (sky === 'storm') c.add('storm');
  if (has(tempC) && tempC >= th.heatwaveC) c.add('heatwave');
  if (sky === 'snow') c.add('snow');
  if (sky === 'smog' || (has(aqi) && aqi >= th.smoggyAqi)) c.add('smoggy');
  if (sky === 'rain') c.add('rain');
  if (sky === 'drizzle') c.add('drizzle');
  if (sky === 'fog') c.add('fog');
  if (has(windKph) && windKph > th.windyKmh) c.add('windy');
  if (has(tempC) && tempC >= th.hotC) c.add('hot');
  if (has(tempC) && tempC <= th.coldC) c.add('cold');
  if (has(tempC) && has(humidity) && humidity >= th.humidPercent && tempC >= th.humidMinC) c.add('humid');
  if ((sky === 'clear' || sky === 'partly') && has(tempC) && has(humidity) && has(windKph) &&
      tempC >= th.pleasantMinC && tempC <= th.pleasantMaxC && humidity < th.pleasantMaxHumidity && windKph < th.pleasantMaxWindKmh) c.add('pleasant');
  if (sky === 'clear') c.add('clear');
  if (sky === 'cloudy' || sky === 'partly') c.add('cloudy');
  for (const t of PRECEDENCE) if (c.has(t)) return t;
  return null;
}

function num(v) { return typeof v === 'number' && isFinite(v) ? v : null; }

const WMO = (code) => {
  if (code === 0 || code === 1) return 'clear';
  if (code === 2) return 'partly';
  if (code === 3) return 'cloudy';
  if (code === 45 || code === 48) return 'fog';
  if (code >= 51 && code <= 57) return 'drizzle';
  if ((code >= 61 && code <= 67) || (code >= 80 && code <= 82)) return 'rain';
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return 'snow';
  if (code >= 95 && code <= 99) return 'storm';
  return null;
};
function observeOpenMeteo(j) {
  const c = j && j.current; if (!c) return null;
  return { sky: WMO(c.weather_code), tempC: num(c.temperature_2m), humidity: num(c.relative_humidity_2m), windKph: num(c.wind_speed_10m), aqi: null };
}

function metSky(sym) {
  const s = String(sym || '').replace(/_(day|night|polartwilight)$/, '');
  if (!s) return null;
  if (s.includes('thunder')) return 'storm';
  if (s.includes('snow')) return 'snow';
  if (s.startsWith('lightrain') || s.startsWith('lightsleet')) return 'drizzle';
  if (s.includes('rain') || s.includes('sleet')) return 'rain';
  if (s === 'fog') return 'fog';
  if (s === 'clearsky' || s === 'fair') return 'clear';
  if (s === 'partlycloudy') return 'partly';
  if (s === 'cloudy') return 'cloudy';
  return null;
}
function observeMetno(j) {
  const ts = j && j.properties && j.properties.timeseries; if (!ts || !ts.length) return null;
  const d = ts[0].data || {}; const i = d.instant && d.instant.details || {};
  const sym = (d.next_1_hours || d.next_6_hours || d.next_12_hours || {}).summary;
  const wind = num(i.wind_speed);
  return { sky: metSky(sym && sym.symbol_code), tempC: num(i.air_temperature), humidity: num(i.relative_humidity),
           windKph: wind == null ? null : Math.round(wind * 3.6 * 10) / 10, aqi: null };
}

const WA = {
  clear: [1000], partly: [1003], cloudy: [1006, 1009],
  fog: [1030, 1135, 1147],
  smog: [1012, 1015, 1018, 1021, 1024, 1027, 1033, 1036, 1039, 1042, 1045, 1048],
  drizzle: [1072, 1150, 1153, 1168, 1171],
  storm: [1087, 1273, 1276, 1279, 1282],
  snow: [1066, 1114, 1117, 1210, 1213, 1216, 1219, 1222, 1225, 1255, 1258],
  rain: [1063, 1069, 1180, 1183, 1186, 1189, 1192, 1195, 1198, 1201, 1204, 1207, 1237, 1240, 1243, 1246, 1249, 1252, 1261, 1264],
};
function waSky(code) { for (const k of Object.keys(WA)) if (WA[k].includes(code)) return k; return null; }
// WeatherAPI gives us-epa-index 1..6, not a number. Use the lower bound of the US AQI band (4 = 151).
function epaToAqi(i) { return ({1:0,2:51,3:101,4:151,5:201,6:301})[i] ?? null; }
function observeWeatherApi(j) {
  const c = j && j.current; if (!c) return null;
  const aq = c.air_quality || {};
  return { sky: waSky(c.condition && c.condition.code), tempC: num(c.temp_c), humidity: num(c.humidity), windKph: num(c.wind_kph), aqi: epaToAqi(aq['us-epa-index']) };
}

function owmSky(id) {
  if (id >= 200 && id < 300) return 'storm';
  if (id === 781) return 'storm';
  if (id >= 300 && id < 400) return 'drizzle';
  if (id >= 500 && id < 600) return 'rain';
  if (id >= 600 && id < 700) return 'snow';
  if (id === 701 || id === 741) return 'fog';
  if ([711, 721, 731, 751, 761, 762].includes(id)) return 'smog';
  if (id === 800) return 'clear';
  if (id === 801 || id === 802) return 'partly';
  if (id === 803 || id === 804) return 'cloudy';
  return null;
}
function observeOwm(j) {
  if (!j || !j.weather || !j.weather.length) return null;
  const w = num(j.wind && j.wind.speed);
  return { sky: owmSky(j.weather[0].id), tempC: num(j.main && j.main.temp), humidity: num(j.main && j.main.humidity),
           windKph: w == null ? null : Math.round(w * 3.6 * 10) / 10, aqi: null };
}

const OBSERVERS = { openmeteo: observeOpenMeteo, metno: observeMetno, weatherapi: observeWeatherApi, openweathermap: observeOwm };
function mapPayload(provider, payload, th) {
  const f = OBSERVERS[provider]; if (!f) throw new Error('unknown provider ' + provider);
  const obs = f(payload); if (!obs) return null;
  return { tag: classify(obs, th), tempC: obs.tempC, humidity: obs.humidity, obs };
}
module.exports = { classify, mapPayload, PRECEDENCE, DEFAULT_TH, OBSERVERS };

if (require.main === module) { // CLI for the Python test: node mapping.js provider file.json
  const fs = require('fs');
  const [, , prov, file] = process.argv;
  const r = mapPayload(prov, JSON.parse(fs.readFileSync(file, 'utf8')));
  process.stdout.write(JSON.stringify(r && r.tag) + '\n');
}
