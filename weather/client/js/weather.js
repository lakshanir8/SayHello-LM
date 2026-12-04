'use strict';
// Client: talks only to YOUR proxy. No provider key ever lives here.
const FRESH_MS = 45 * 60000 /* client cache */, STALE_MS = 3 * 3600000, TIMEOUT_MS = 3000;
const SEVERE = ['storm', 'heatwave', 'smoggy'];
const CHANCE = { normal: 0.33, severe: 0.6 };
const KEY = 'sayhello.weather.v1';

const COORD_DECIMALS = 1; // about 11 km, matches coordinateDecimals in config.example.json
function roundCoord(v) { const p = Math.pow(10, COORD_DECIMALS); return Math.round(v * p) / p; } // never send exact location

function readCache(storage, now) {
  try {
    const e = JSON.parse(storage.getItem(KEY) || 'null');
    if (!e || typeof e.fetchedAt !== 'number') return null;
    const age = now - e.fetchedAt;
    return { tag: e.tag, ageMs: age, fresh: age <= FRESH_MS, usable: age <= STALE_MS };
  } catch (_) { return null; }
}
// Non-blocking read for the greeting code. Returns tag or null. Never awaits the network.
function cachedTag({ storage, now = Date.now() }) {
  const c = readCache(storage, now);
  return c && c.usable ? c.tag : null;
}
async function getWeatherTag(lat, lon, { proxyUrl, storage, fetchImpl = fetch, now = () => Date.now(), timeoutMs = TIMEOUT_MS }) {
  const c = readCache(storage, now());
  if (c && c.fresh) return c.tag;
  try {
    const ctl = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timer = ctl ? setTimeout(() => ctl.abort(), timeoutMs) : null;
    const url = `${proxyUrl}/weather?lat=${roundCoord(lat)}&lon=${roundCoord(lon)}`;
    const res = await fetchImpl(url, ctl ? { signal: ctl.signal } : {});
    if (timer) clearTimeout(timer);
    if (!res.ok) throw new Error('http ' + res.status);
    const j = await res.json();
    const tag = j.tag === undefined ? null : j.tag;
    storage.setItem(KEY, JSON.stringify({ tag, fetchedAt: now() }));
    return tag;
  } catch (_) {
    return c && c.usable ? c.tag : null;
  }
}
// Decide whether to use a weather greeting now. tag is the short tag ("rain"). rng() in [0,1).
function weatherGreeting(tag, rng) {
  if (tag == null) return null;
  const severe = SEVERE.includes(tag);
  if (!(rng() < (severe ? CHANCE.severe : CHANCE.normal))) return null;
  return { situation: 'weather_' + tag, tone: severe ? 'plain' : null };
}
module.exports = { getWeatherTag, cachedTag, weatherGreeting, roundCoord, FRESH_MS, STALE_MS, SEVERE, CHANCE };
