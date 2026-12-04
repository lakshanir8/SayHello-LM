'use strict';
// Weather proxy core. All I/O is injected (fetch, clock) so tests never touch the network.
const { mapPayload } = require('./mapping');

const ATTRIBUTION = {
  metno: 'Weather data from MET Norway (CC BY 4.0)',
  openmeteo: 'Weather data by Open-Meteo.com (CC BY 4.0)',
  weatherapi: 'Powered by WeatherAPI.com',
  openweathermap: 'Weather data from OpenWeather',
};
const NON_COMMERCIAL = new Set(['openmeteo']);
const BAD_UA = ['mytestapp', 'wget', 'dalvik', 'okhttp', 'curl', 'python-requests', 'node-fetch', 'axios', 'mozilla'];

function validateUserAgent(ua) {
  if (!ua || !String(ua).trim()) throw new Error('WEATHER_UA is empty');
  const l = String(ua).toLowerCase();
  for (const b of BAD_UA) if (l.includes(b)) throw new Error('WEATHER_UA is generic (' + b + ')');
  const hasEmail = /[^\s@]+@[^\s@]+\.[^\s@]+/.test(ua);
  const hasSite = /https?:\/\/[a-z0-9.-]+\.[a-z]{2,}/i.test(ua);
  if (!hasEmail && !hasSite) throw new Error('WEATHER_UA needs a contact email or site');
  return true;
}

function roundCoord(v, decimals) { const p = Math.pow(10, decimals); return Math.round(v * p) / p; }
function truncCoord(v, decimals) { const p = Math.pow(10, decimals); return Math.trunc(v * p) / p; }

// Decide which providers may run. Throws if none can.
function usableProviders(cfg, env) {
  const out = []; const skipped = {};
  for (const p of cfg.providers) {
    if (cfg.commercial && NON_COMMERCIAL.has(p)) { skipped[p] = 'licence: non-commercial only'; continue; }
    if (p === 'weatherapi' && !env.WEATHERAPI_KEY) { skipped[p] = 'no key'; continue; }
    if (p === 'openweathermap' && !env.OPENWEATHERMAP_KEY) { skipped[p] = 'no key'; continue; }
    if (p === 'metno') { try { validateUserAgent(env.WEATHER_UA); } catch (e) { skipped[p] = e.message; continue; } }
    out.push(p);
  }
  if (!out.length) throw new Error('no usable provider: ' + JSON.stringify(skipped));
  return { providers: out, skipped };
}

function buildRequest(p, lat, lon, env) {
  switch (p) {
    case 'metno': return { url: `https://api.met.no/weatherapi/locationforecast/2.0/compact?lat=${truncCoord(lat, 4)}&lon=${truncCoord(lon, 4)}`, headers: { 'User-Agent': env.WEATHER_UA } };
    case 'openmeteo': return { url: `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m&wind_speed_unit=kmh`, headers: {} };
    case 'weatherapi': return { url: `https://api.weatherapi.com/v1/current.json?key=${encodeURIComponent(env.WEATHERAPI_KEY)}&q=${lat},${lon}&aqi=yes`, headers: {} };
    case 'openweathermap': return { url: `https://api.openweathermap.org/data/2.5/weather?lat=${lat}&lon=${lon}&units=metric&appid=${encodeURIComponent(env.OPENWEATHERMAP_KEY)}`, headers: {} };
  }
  throw new Error('unknown provider ' + p);
}

function createProxy({ config, env, fetchImpl, now = () => Date.now(), log = () => {} }) {
  const { providers } = usableProviders(config, env);
  const cache = new Map();      // key -> {result, fetchedAt, expiresAt, lastModified}
  const backoff = new Map();    // provider -> until ms
  const calls = { total: 0, byProvider: {} };
  const ttlMs = config.cacheTtlMinutes * 60000;
  const staleMs = config.staleMaxMinutes * 60000;

  async function callProvider(p, lat, lon, prev) {
    const req = buildRequest(p, lat, lon, env);
    if (p === 'metno' && prev && prev.lastModified) req.headers['If-Modified-Since'] = prev.lastModified;
    calls.total++; calls.byProvider[p] = (calls.byProvider[p] || 0) + 1;
    const res = await fetchImpl(req.url, { headers: req.headers, timeoutMs: config.timeoutMs });
    if (res.status === 203) log('warn: ' + p + ' returned 203 (deprecated API version)');
    if (res.status === 429) { backoff.set(p, now() + config.backoffMinutes * 60000); throw new Error(p + ' 429'); }
    if (res.status === 304 && prev) return { result: prev.result, expiresAt: parseExpires(res, now, ttlMs), lastModified: prev.lastModified, notModified: true };
    if (res.status < 200 || res.status >= 300) throw new Error(p + ' http ' + res.status);
    const mapped = mapPayload(p, await res.json(), config.thresholds);
    if (!mapped) throw new Error(p + ' unreadable payload');
    const result = { tag: mapped.tag, tempC: mapped.tempC, humidity: mapped.humidity, source: p, attribution: ATTRIBUTION[p] };
    let exp = now() + ttlMs;
    if (p === 'metno') exp = Math.max(parseExpires(res, now, ttlMs), now()); // honour Expires
    if (p === 'weatherapi') exp = Math.min(exp, now() + 60 * 60000); // provider cache limit: current <= 60 min
    const lm = res.headers && res.headers.get && res.headers.get('last-modified');
    return { result, expiresAt: exp, lastModified: lm || null };
  }
  function parseExpires(res, nowFn, dflt) {
    const h = res.headers && res.headers.get && res.headers.get('expires');
    const t = h ? Date.parse(h) : NaN;
    return isNaN(t) ? nowFn() + dflt : t;
  }

  async function getWeather(latIn, lonIn) {
    const lat = Number(latIn), lon = Number(lonIn);
    if (!isFinite(lat) || !isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return { status: 400, body: { error: 'bad coordinates' } };
    const rl = roundCoord(lat, config.coordinateDecimals), ro = roundCoord(lon, config.coordinateDecimals);
    const key = rl + ',' + ro; const t = now(); const hit = cache.get(key);
    if (hit && t < hit.expiresAt) return ok(hit, false);
    let lastErr = null;
    for (const p of providers) {
      if ((backoff.get(p) || 0) > t) continue;
      try {
        const r = await callProvider(p, rl, ro, hit && hit.result.source === p ? hit : null);
        const e = { result: r.result, fetchedAt: now(), expiresAt: r.expiresAt, lastModified: r.lastModified };
        cache.set(key, e); return ok(e, false);
      } catch (err) { lastErr = err; log('provider failed: ' + p + ' ' + String(err.message).replace(/key=[^&\s]+|appid=[^&\s]+/g, '[redacted]')); }
    }
    if (hit && t - hit.fetchedAt <= staleMs) return ok(hit, true);
    return { status: 503, body: { error: 'no provider available' } };
  }
  function ok(e, stale) {
    return { status: 200, body: Object.assign({}, e.result, { fetchedAt: new Date(e.fetchedAt).toISOString(), stale }) };
  }
  async function handle(urlStr) {
    const u = new URL(urlStr, 'http://x');
    if (u.pathname !== '/weather') return { status: 404, body: { error: 'not found' } };
    return getWeather(u.searchParams.get('lat'), u.searchParams.get('lon'));
  }
  return { getWeather, handle, providers, calls, cache };
}
module.exports = { createProxy, validateUserAgent, usableProviders, roundCoord, truncCoord, ATTRIBUTION };
