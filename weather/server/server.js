'use strict';
// Run: WEATHER_UA="SayHello/1.0 you@example.org" node weather/server/server.js
const http = require('http');
const fs = require('fs');
const path = require('path');
const { createProxy } = require('./proxy');
const cfgPath = process.env.WEATHER_CONFIG || path.join(__dirname, '..', 'config.json');
const cfg = JSON.parse(fs.readFileSync(fs.existsSync(cfgPath) ? cfgPath : path.join(__dirname, '..', 'config.example.json'), 'utf8'));
if (process.env.COMMERCIAL === 'true') cfg.commercial = true;
const realFetch = async (url, opt) => {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), opt.timeoutMs || 3000);
  try { return await fetch(url, { headers: opt.headers, signal: ctl.signal }); } finally { clearTimeout(t); }
};
const proxy = createProxy({ config: cfg, env: process.env, fetchImpl: realFetch, log: (m) => console.error(m) });
http.createServer(async (req, res) => {
  const r = await proxy.handle(req.url);
  res.writeHead(r.status, { 'content-type': 'application/json', 'access-control-allow-origin': '*' });
  res.end(JSON.stringify(r.body));
}).listen(Number(process.env.PORT || 8787), () => console.error('providers: ' + proxy.providers.join(',')));
