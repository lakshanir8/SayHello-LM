// No live network. Run: node tests/test_weather.mjs
import fs from 'fs'; import assert from 'assert'; import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { createProxy, validateUserAgent, usableProviders, roundCoord, truncCoord } = require('../weather/server/proxy.js');
const { mapPayload } = require('../weather/server/mapping.js');
const client = require('../weather/client/js/weather.js');
const cfgExample = JSON.parse(fs.readFileSync('weather/config.example.json', 'utf8'));
const cfg0 = { ...cfgExample, commercial: false };
const fx = (p, n) => JSON.parse(fs.readFileSync(`weather/fixtures/${p}/${n}.json`, 'utf8'));
const GOODENV = { WEATHER_UA: 'SayHello/1.0 contact@example.org', WEATHERAPI_KEY: 'k1', OPENWEATHERMAP_KEY: 'k2' };
let n = 0, failed = 0;
async function t(name, f) { try { await f(); n++; console.log('ok', name); } catch (e) { failed++; console.log('FAIL', name, e.message); } }
const res = (status, body, headers = {}) => ({ status, headers: { get: (k) => headers[k.toLowerCase()] || null }, json: async () => body });
function clock(start = Date.parse('2026-12-04T10:00:00Z')) { let t0 = start; return { now: () => t0, adv: (m) => { t0 += m * 60000; } }; }

await t('fixtures map to expected tags', () => {
  const exp = JSON.parse(fs.readFileSync('weather/tests/expected.json', 'utf8'));
  for (const [k, v] of Object.entries(exp)) { const [p] = k.split('/'); assert.strictEqual(mapPayload(p, JSON.parse(fs.readFileSync(`weather/fixtures/${k}.json`, 'utf8'))).tag, v, k); }
});
await t('unreadable payload -> null result', () => { assert.strictEqual(mapPayload('openmeteo', {}), null); });
await t('UA validation', () => {
  assert.throws(() => validateUserAgent(''));
  for (const bad of ['MyTestApp/1.0 a@b.org', 'curl/8 a@b.org', 'okhttp/4 a@b.org', 'Dalvik/2 a@b.org', 'wget a@b.org', 'SayHello/1.0']) assert.throws(() => validateUserAgent(bad), bad);
  assert.ok(validateUserAgent('SayHello/1.0 a@b.org')); assert.ok(validateUserAgent('SayHello/1.0 https://example.org'));
});
await t('licence guard blocks openmeteo when commercial', () => {
  const r = usableProviders({ ...cfg0, commercial: true, providers: ['openmeteo', 'weatherapi'] }, GOODENV);
  assert.deepStrictEqual(r.providers, ['weatherapi']); assert.ok(/non-commercial/.test(r.skipped.openmeteo));
  assert.throws(() => usableProviders({ ...cfg0, commercial: true, providers: ['openmeteo'] }, GOODENV));
  assert.ok(usableProviders({ ...cfg0, commercial: false, providers: ['openmeteo'] }, GOODENV).providers.includes('openmeteo'));
});
await t('example config is commercial and refuses to start with openmeteo only', () => {
  assert.strictEqual(cfgExample.commercial, true);
  assert.throws(() => createProxy({ config: { ...cfgExample, providers: ['openmeteo'] }, env: GOODENV, fetchImpl: async () => { throw new Error('no'); } }), /no usable provider/);
});
await t('missing key / bad UA skips provider (2)', () => {
  const r = usableProviders({ ...cfg0, providers: ['metno', 'weatherapi', 'openmeteo'] }, { WEATHER_UA: 'curl/8 a@b.org' });
  assert.deepStrictEqual(r.providers, ['openmeteo']); assert.ok(r.skipped.metno); assert.ok(r.skipped.weatherapi);
});
await t('rounding and MET truncation', () => {
  assert.strictEqual(roundCoord(13.08271, 2), 13.08); assert.strictEqual(truncCoord(13.123456789, 4), 13.1234);
});
await t('rounded cache key, MET url has <=4 decimals and UA', async () => {
  const c = clock(); const seen = [];
  const p = createProxy({ config: { ...cfg0, providers: ['metno'] }, env: GOODENV, now: c.now, fetchImpl: async (u, o) => { seen.push([u, o]); return res(200, fx('metno', 'rain'), { expires: new Date(c.now() + 600000).toUTCString() }); } });
  const a = await p.getWeather(13.08271, 80.27073); const b = await p.getWeather(13.0849, 80.2699);
  assert.strictEqual(seen.length, 1); assert.strictEqual(a.body.tag, 'rain'); assert.strictEqual(b.body.stale, false);
  assert.ok(/lat=13.1&lon=80.3$/.test(seen[0][0])); assert.strictEqual(seen[0][1].headers['User-Agent'], GOODENV.WEATHER_UA);
  assert.ok(a.body.attribution.includes('MET Norway'));
});
await t('TTL: fresh until 60 min, refetch after (fake clock)', async () => {
  const c = clock(); let calls = 0;
  const p = createProxy({ config: { ...cfg0, providers: ['openmeteo'] }, env: GOODENV, now: c.now, fetchImpl: async () => { calls++; return res(200, fx('openmeteo', 'rain')); } });
  await p.getWeather(1, 1); c.adv(59); await p.getWeather(1, 1); assert.strictEqual(calls, 1);
  c.adv(2); await p.getWeather(1, 1); assert.strictEqual(calls, 2);
});
await t('WeatherAPI current cache never above 60 min', async () => {
  const c = clock(); let calls = 0;
  const p = createProxy({ config: { ...cfg0, providers: ['weatherapi'], cacheTtlMinutes: 120 }, env: GOODENV, now: c.now, fetchImpl: async () => { calls++; return res(200, fx('weatherapi', 'rain')); } });
  await p.getWeather(1, 1); c.adv(61); await p.getWeather(1, 1); assert.strictEqual(calls, 2);
});
await t('stale served when all providers fail, up to 180 min, then 503', async () => {
  const c = clock(); let fail = false;
  const p = createProxy({ config: { ...cfg0, providers: ['openmeteo'] }, env: GOODENV, now: c.now, fetchImpl: async () => { if (fail) throw new Error('down'); return res(200, fx('openmeteo', 'fog')); } });
  await p.getWeather(1, 1); fail = true; c.adv(60);
  const s = await p.getWeather(1, 1); assert.strictEqual(s.status, 200); assert.strictEqual(s.body.stale, true); assert.strictEqual(s.body.tag, 'fog');
  c.adv(130); const e = await p.getWeather(1, 1); assert.strictEqual(e.status, 503);
});
await t('failover to next provider on error, 429 triggers backoff', async () => {
  const c = clock(); const urls = [];
  const p = createProxy({ config: { ...cfg0, cacheTtlMinutes: 1, providers: ['metno', 'weatherapi'] }, env: GOODENV, now: c.now, fetchImpl: async (u) => { urls.push(u); return u.includes('met.no') ? res(429, {}) : res(200, fx('weatherapi', 'storm')); } });
  const a = await p.getWeather(5, 5); assert.strictEqual(a.body.source, 'weatherapi'); assert.strictEqual(a.body.tag, 'storm');
  c.adv(2); await p.getWeather(5, 5); const metCalls = urls.filter((u) => u.includes('met.no')).length;
  assert.strictEqual(metCalls, 1, 'metno skipped during 5 min backoff');
  c.adv(5); urls.length = 0; await p.getWeather(5, 5); assert.ok(urls.some((u) => u.includes('met.no')), 'metno retried after backoff');
});
await t('MET If-Modified-Since and 304 reuse', async () => {
  const c = clock(); const hdrs = [];
  let n2 = 0;
  const p = createProxy({ config: { ...cfg0, providers: ['metno'] }, env: GOODENV, now: c.now, fetchImpl: async (u, o) => { hdrs.push(o.headers); n2++; return n2 === 1 ? res(200, fx('metno', 'cloudy'), { 'last-modified': 'Fri, 04 Dec 2026 09:55:00 GMT', expires: new Date(c.now() + 60000).toUTCString() }) : res(304, null, { expires: new Date(c.now() + 600000).toUTCString() }); } });
  await p.getWeather(2, 2); c.adv(2); const r = await p.getWeather(2, 2);
  assert.strictEqual(hdrs[1]['If-Modified-Since'], 'Fri, 04 Dec 2026 09:55:00 GMT'); assert.strictEqual(r.body.tag, 'cloudy');
});
await t('no key, UA or other secret in response or logs', async () => {
  const logs = []; const c = clock();
  const p = createProxy({ config: { ...cfg0, providers: ['weatherapi'] }, env: GOODENV, now: c.now, log: (m) => logs.push(m), fetchImpl: async (u) => { throw new Error('boom ' + u); } });
  const r = await p.getWeather(1, 1); assert.strictEqual(r.status, 503);
  const ok = createProxy({ config: { ...cfg0, providers: ['weatherapi'] }, env: GOODENV, now: c.now, fetchImpl: async () => res(200, fx('weatherapi', 'rain')) });
  const j = JSON.stringify((await ok.getWeather(1, 1)).body);
  assert.ok(!j.includes('k1')); assert.ok(!logs.join(' ').includes('key=k1'), logs.join(' '));
});
await t('bad coordinates -> 400, bad path -> 404', async () => {
  const p = createProxy({ config: { ...cfg0, providers: ['openmeteo'] }, env: GOODENV, fetchImpl: async () => res(200, fx('openmeteo', 'rain')) });
  assert.strictEqual((await p.handle('/weather?lat=abc&lon=1')).status, 400); assert.strictEqual((await p.handle('/weather?lat=95&lon=1')).status, 400);
  assert.strictEqual((await p.handle('/x')).status, 404); assert.strictEqual((await p.handle('/weather?lat=1&lon=2')).status, 200);
});
await t('call volume arithmetic: 100 locations x 24 x 30 = 72000', () => { assert.strictEqual(100 * 24 * 30, 72000); assert.ok(72000 <= 100000); });
// client
const mem = () => { let v = null; return { getItem: () => v, setItem: (_, x) => { v = x; } }; };
await t('client: round, cache 45 min, stale 3 h, null after', async () => {
  const st = mem(); let t0 = 1e12; const urls = []; let up = true;
  const f = async (u) => { urls.push(u); if (!up) throw new Error('x'); return { ok: true, json: async () => ({ tag: 'rain' }) }; };
  const o = { proxyUrl: 'https://p', storage: st, fetchImpl: f, now: () => t0 };
  assert.strictEqual(await client.getWeatherTag(13.08271, 80.27073, o), 'rain'); assert.ok(urls[0].endsWith('lat=13.1&lon=80.3'));
  t0 += 44 * 60000; await client.getWeatherTag(1, 1, o); assert.strictEqual(urls.length, 1);
  up = false; t0 += 60 * 60000; assert.strictEqual(await client.getWeatherTag(1, 1, o), 'rain');
  t0 += 3 * 3600000; assert.strictEqual(await client.getWeatherTag(1, 1, o), null);
  assert.strictEqual(client.cachedTag({ storage: st, now: t0 }), null);
});
await t('client: severe -> plain tone, chances', () => {
  assert.deepStrictEqual(client.weatherGreeting('storm', () => 0.5), { situation: 'weather_storm', tone: 'plain' });
  assert.strictEqual(client.weatherGreeting('storm', () => 0.7), null);
  assert.deepStrictEqual(client.weatherGreeting('rain', () => 0.3), { situation: 'weather_rain', tone: null });
  assert.strictEqual(client.weatherGreeting('rain', () => 0.4), null); assert.strictEqual(client.weatherGreeting(null, () => 0), null);
});
await t('clients contain no key material', () => {
  for (const f of ['weather/client/js/weather.js', 'weather/client/kotlin/Weather.kt']) assert.ok(!/api[_-]?key|appid=|key=/i.test(fs.readFileSync(f, 'utf8')), f);
});
console.log(`${n} passed, ${failed} failed`); process.exit(failed ? 1 : 0);
