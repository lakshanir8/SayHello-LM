// Writes weather/fixtures/<provider>/*.json and weather/tests/expected.json.
// Fixtures are HAND-BUILT from the providers' documented response shapes, NOT recorded live calls.
import fs from 'fs';
const out = 'weather/fixtures';
// case: [name, sky-ish provider value, tempC, rh, windKph, expectedTag]
const C = {
  storm:    ['thunderstorm', 27, 85, 30, 'storm'],
  heatwave: ['clear_heat',   43, 20, 10, 'heatwave'],
  snow:     ['snow',         -2, 80, 10, 'snow'],
  rain:     ['rain',         24, 90, 12, 'rain'],
  drizzle:  ['drizzle',      20, 85, 8,  'drizzle'],
  fog:      ['fog',          14, 98, 4,  'fog'],
  windy:    ['clear_wind',   22, 50, 55, 'windy'],
  hot:      ['clear_hot',    36, 40, 10, 'hot'],
  cold:     ['cloud_cold',   6,  60, 8,  'cold'],
  humid:    ['cloud_humid',  30, 90, 8,  'humid'],
  pleasant: ['clear_mild',   23, 55, 10, 'pleasant'],
  clear:    ['clear_warm',   31, 50, 10, 'clear'],
  cloudy:   ['overcast',     22, 60, 10, 'cloudy'],
};
const WMO = { thunderstorm: 95, clear_heat: 0, snow: 73, rain: 63, drizzle: 53, fog: 45, clear_wind: 1, clear_hot: 0, cloud_cold: 3, cloud_humid: 3, clear_mild: 1, clear_warm: 0, overcast: 3 };
const MET = { thunderstorm: 'heavyrainandthunder', clear_heat: 'clearsky_day', snow: 'snow', rain: 'rain', drizzle: 'lightrain', fog: 'fog', clear_wind: 'fair_day', clear_hot: 'clearsky_day', cloud_cold: 'cloudy', cloud_humid: 'cloudy', clear_mild: 'fair_day', clear_warm: 'clearsky_day', overcast: 'cloudy' };
const WA = { thunderstorm: [1276, 'Moderate or heavy rain with thunder'], clear_heat: [1000, 'Sunny'], snow: [1219, 'Moderate snow'], rain: [1189, 'Moderate rain'], drizzle: [1153, 'Light drizzle'], fog: [1135, 'Fog'], clear_wind: [1000, 'Sunny'], clear_hot: [1000, 'Sunny'], cloud_cold: [1006, 'Cloudy'], cloud_humid: [1009, 'Overcast'], clear_mild: [1000, 'Sunny'], clear_warm: [1000, 'Sunny'], overcast: [1009, 'Overcast'] };
const OWM = { thunderstorm: [211, 'thunderstorm'], clear_heat: [800, 'clear sky'], snow: [601, 'snow'], rain: [501, 'moderate rain'], drizzle: [301, 'drizzle'], fog: [741, 'fog'], clear_wind: [800, 'clear sky'], clear_hot: [800, 'clear sky'], cloud_cold: [804, 'overcast clouds'], cloud_humid: [804, 'overcast clouds'], clear_mild: [800, 'clear sky'], clear_warm: [800, 'clear sky'], overcast: [804, 'overcast clouds'] };
const expected = {};
function put(prov, name, tagKey, body) {
  fs.mkdirSync(`${out}/${prov}`, { recursive: true });
  fs.writeFileSync(`${out}/${prov}/${name}.json`, JSON.stringify(body, null, 2) + '\n');
  expected[`${prov}/${name}`] = C[tagKey][4];
}
for (const [k, [s, t, rh, w]] of Object.entries(C)) {
  put('openmeteo', k, k, { latitude: 13.08, longitude: 80.27, current_units: { temperature_2m: '°C', wind_speed_10m: 'km/h' }, current: { time: '2026-12-04T10:00', temperature_2m: t, relative_humidity_2m: rh, weather_code: WMO[s], wind_speed_10m: w } });
  put('metno', k, k, { type: 'Feature', properties: { meta: { units: { air_temperature: 'celsius', wind_speed: 'm/s' } }, timeseries: [{ time: '2026-12-04T10:00:00Z', data: { instant: { details: { air_temperature: t, relative_humidity: rh, wind_speed: Math.round(w / 3.6 * 10) / 10 } }, next_1_hours: { summary: { symbol_code: MET[s] } } } }] } });
  put('weatherapi', k, k, { location: { name: 'Fixture' }, current: { temp_c: t, humidity: rh, wind_kph: w, condition: { text: WA[s][1], code: WA[s][0] } } });
  put('openweathermap', k, k, { weather: [{ id: OWM[s][0], main: OWM[s][1], description: OWM[s][1] }], main: { temp: t, humidity: rh }, wind: { speed: Math.round(w / 3.6 * 10) / 10 } });
}
// smog cases
C.smog = ['smog', 30, 40, 8, 'smoggy'];
put('weatherapi', 'smog_code', 'smog', { current: { temp_c: 30, humidity: 40, wind_kph: 8, condition: { text: 'Smog', code: 1039 } } });
put('weatherapi', 'smog_aqi', 'smog', { current: { temp_c: 30, humidity: 40, wind_kph: 8, condition: { text: 'Sunny', code: 1000 }, air_quality: { 'us-epa-index': 4, pm2_5: 80.2 } } });
put('openweathermap', 'smog_haze', 'smog', { weather: [{ id: 721, main: 'Haze' }], main: { temp: 30, humidity: 40 }, wind: { speed: 2.2 } });
// boundary cases (Open-Meteo shape; fields omitted where the case is about a missing value)
const B = [
  ['b_temp35_hot',   { t: 35,   h: 40, w: 10, c: 0 }, 'hot'],
  ['b_temp349',      { t: 34.9, h: 40, w: 10, c: 0 }, 'clear'],
  ['b_temp10_cold',  { t: 10,   h: 50, w: 10, c: 3 }, 'cold'],
  ['b_temp101',      { t: 10.1, h: 50, w: 10, c: 3 }, 'cloudy'],
  ['b_rh80_at28',    { t: 28,   h: 80, w: 10, c: 3 }, 'humid'],
  ['b_rh79_at28',    { t: 28,   h: 79, w: 10, c: 3 }, 'cloudy'],
  ['b_wind30',       { t: 24,   h: 50, w: 30, c: 0 }, 'clear'],
  ['b_wind301',      { t: 24,   h: 50, w: 30.1, c: 0 }, 'windy'],
  ['b_missing_rh',   { t: 24,   w: 10, c: 0 }, 'clear'],
  ['b_missing_wind', { t: 24,   h: 50, c: 0 }, 'clear'],
  ['b_pleasant_edge',{ t: 20,   h: 69, w: 19, c: 2 }, 'pleasant'],
  ['b_rain_beats_hot', { t: 36, h: 50, w: 10, c: 63 }, 'rain'],
  ['b_heatwave_beats_rain', { t: 41, h: 50, w: 10, c: 63 }, 'heatwave'],
  ['b_storm_beats_all', { t: 41, h: 90, w: 60, c: 95 }, 'storm'],
];
for (const [name, v, tag] of B) {
  const cur = { time: '2026-12-04T10:00', temperature_2m: v.t, weather_code: v.c };
  if (v.h !== undefined) cur.relative_humidity_2m = v.h; if (v.w !== undefined) cur.wind_speed_10m = v.w;
  fs.mkdirSync(`${out}/openmeteo`, { recursive: true });
  fs.writeFileSync(`${out}/openmeteo/${name}.json`, JSON.stringify({ current: cur }, null, 2) + '\n');
  expected[`openmeteo/${name}`] = tag;
}
fs.mkdirSync('weather/tests', { recursive: true });
fs.writeFileSync('weather/tests/expected.json', JSON.stringify(expected, null, 2) + '\n');
console.log(Object.keys(expected).length + ' fixtures');
