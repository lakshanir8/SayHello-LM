// Port of scripts/validate3.py (tags_version 2). ES module, no dependencies.
// Rule order, token rules and grammar expansion must stay identical to the Python reference.
// Data: grammar/tags.json and grammar/grammar.json (loaded in Node; call init(tags, grammar) elsewhere).
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

let TAGS = null, GRAMMAR = null, C = null;
const cache = new Map();

export function init(tags, grammar) {
  TAGS = tags; GRAMMAR = grammar; cache.clear();
  const R = tags.text_rules;
  C = {
    R, banned: new Set(R.banned_words), slang: new Set(R.slang_formal),
    guilt: phrases(R.guilt_phrases), pressM: phrases(R.pressure_words_motivational), pressS: phrases(R.pressure_words_social),
    med: phrases(R.medical_words), sev: phrases(R.severe_advice_phrases), jokes: R.joke_markers.map(asciiLower),
  };
}
const here = dirname(fileURLToPath(import.meta.url));
export function loadDefault() {
  const g = join(here, "..", "..", "grammar");
  init(JSON.parse(readFileSync(join(g, "tags.json"), "utf8")), JSON.parse(readFileSync(join(g, "grammar.json"), "utf8")));
}

const isLetter = (o) => (o >= 65 && o <= 90) || (o >= 97 && o <= 122) || o > 127;
const asciiLower = (s) => s.replace(/[A-Z]/g, (c) => String.fromCharCode(c.charCodeAt(0) + 32));
function tokens(s) {
  s = s.split("\u2019").join("'").split("\u2018").join("'");
  const out = []; let cur = "";
  for (let i = 0; i < s.length; i++) {
    const o = s.charCodeAt(i);
    if (isLetter(o)) cur += (o >= 65 && o <= 90) ? String.fromCharCode(o + 32) : s[i];
    else if (cur) { out.push(cur); cur = ""; }
  }
  if (cur) out.push(cur);
  return out;
}
function phrases(l) { return l.map(tokens); }
function hasSeq(t, seq) {
  const n = seq.length;
  for (let i = 0; i + n <= t.length; i++) { let ok = true; for (let j = 0; j < n; j++) if (t[i + j] !== seq[j]) { ok = false; break; } if (ok) return true; }
  return false;
}
const anySeq = (t, l) => l.some((p) => hasSeq(t, p));
const inRanges = (o, rs) => rs.some(([a, b]) => o >= a && o <= b);
function cpLen(s) { let n = 0; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); if (!(c >= 0xdc00 && c <= 0xdfff)) n++; } return n; }
function matchAny(v, pats) { return pats.some((p) => (p.endsWith("*") ? v.startsWith(p.slice(0, -1)) : v === p)); }
function trimAscii(s) { let a = 0, b = s.length; while (a < b && " \t\r\n".includes(s[a])) a++; while (b > a && " \t\r\n".includes(s[b - 1])) b--; return s.slice(a, b); }
function cpOf(s, i) { return s.codePointAt(i); }
const isWc = (ch) => /^[A-Za-z0-9_]$/.test(ch);

function sitInfo(sit) {
  const s = TAGS.situations[sit];
  if (s === undefined) return null;
  let ph = s.placeholders;
  if (ph === undefined) { ph = ["name"]; for (const [g, d] of Object.entries(TAGS.situation_group_defaults)) if (matchAny(sit, [g])) ph = d.placeholders; }
  return { placeholders: new Set(ph), required: s.required || [], apps: s.apps === undefined ? null : s.apps, severe: !!s.severe };
}
function phNames(t) { const out = []; const re = /\{([A-Za-z0-9_]+)\}/g; let m; while ((m = re.exec(t))) out.push(m[1]); return out; }
function repeatedWord(t) {
  const p = t.split(" ");
  for (let i = 0; i + 2 < p.length; i++) {
    let a = p[i], j = 0; while (j < a.length && !isWc(a[j])) j++; a = a.slice(j);
    let c = p[i + 2], k = c.length; while (k > 0 && !isWc(c[k - 1])) k--; c = c.slice(0, k);
    const b = p[i + 1];
    if (a && b && c && [...(a + b + c)].every(isWc) && asciiLower(a) === asciiLower(b) && asciiLower(b) === asciiLower(c)) return true;
  }
  return false;
}
function ampm(bare) {
  if (tokens(bare).some((x) => x === "am" || x === "pm")) return true;
  const low = asciiLower(bare);
  for (const nd of ["a.m.", "p.m."]) { let i = low.indexOf(nd); while (i >= 0) { if (i === 0 || !isLetter(low.charCodeAt(i - 1))) return true; i = low.indexOf(nd, i + 1); } }
  return false;
}

// ---- grammar expansion (same semantics as validate3.expand_rule) ----
function resolve(ref, slot, app) {
  const [kind, name] = [ref.slice(1, ref.indexOf(".")), ref.slice(ref.indexOf(".") + 1)];
  let v = GRAMMAR[kind][name];
  if (!Array.isArray(v)) v = (slot in v) ? v[slot] : (v[app] || []);
  return v;
}
const expandLists = (items, slot, app) => items.flatMap((x) => (x.startsWith("$") ? resolve(x, slot, app) : [x]));
function ruleMatches(w, sit, slot, app, tone, region) {
  return w.sit.includes(sit) && w.slot.includes(slot) && w.tone.includes(tone) && w.region.includes(region) && (!("app" in w) || w.app.includes(app));
}
function expandRule(r, slot, app) {
  if (r.lines) return r.lines.slice();
  const pools = { L: expandLists(r.L, slot, app), F: r.forms, T: expandLists(r.T, slot, app) };
  const [x, y, z] = r.loop.split(""); const out = [];
  for (const a of pools[x]) for (const b of pools[y]) for (const c of pools[z]) {
    const d = { [x]: a, [y]: b, [z]: c };
    out.push(d.F.split("{L}").join(d.L).split("{T}").join(d.T));
  }
  return out;
}
const rulesFor = (sit, slot, app, tone, region) => GRAMMAR.rules.filter((r) => ruleMatches(r.where, sit, slot, app, tone, region));
function lineSet(sit, slot, app, tone, region) {
  const k = [sit, slot, app, tone, region].join("\u0001");
  if (!cache.has(k)) { const s = new Set(); for (const r of rulesFor(sit, slot, app, tone, region)) for (const l of expandRule(r, slot, app)) s.add(l); cache.set(k, s); }
  return cache.get(k);
}
function membership(t, sit, slot, app, tone, region) {
  if (lineSet(sit, slot, app, tone, region).has(t)) return null;
  if (sit !== "timeOfDay") return "template_not_in_grammar";
  const rs = rulesFor(sit, slot, app, tone, region).filter((r) => !r.lines);
  let best = "form_not_in_grammar"; const allop = new Set();
  for (const v of Object.values(GRAMMAR.openers)) { if (Array.isArray(v)) v.forEach((x) => allop.add(x)); else for (const l of Object.values(v)) l.forEach((x) => allop.add(x)); }
  for (const r of rs) {
    const Ls = expandLists(r.L, slot, app); const Ts = new Set(expandLists(r.T, slot, app));
    for (const f of r.forms) {
      let pre, suf; if (f.includes("{T}")) { const i = f.indexOf("{T}"); pre = f.slice(0, i); suf = f.slice(i + 3); } else { pre = f; suf = ""; }
      for (const L of Ls) {
        const p2 = pre.split("{L}").join(L), s2 = suf.split("{L}").join(L);
        if (t.startsWith(p2) && t.endsWith(s2) && t.length >= p2.length + s2.length) {
          const mid = s2 ? t.slice(p2.length, t.length - s2.length) : t.slice(p2.length);
          if (Ts.has(mid)) return null; best = "tail_not_for_slot";
        }
      }
    }
  }
  if (best === "tail_not_for_slot") return best;
  for (const r of rs) for (const f of r.forms) {
    const pre = f.includes("{T}") ? f.slice(0, f.indexOf("{T}")) : f; const Ls = expandLists(r.L, slot, app);
    for (const L of allop) if (t.startsWith(pre.split("{L}").join(L)) && !Ls.includes(L)) return "opener_not_for_slot";
  }
  return best;
}

export function validate(text, sit = "timeOfDay", app = "generic", slot = null, tone = "plain", region = "gen", mode = "strict") {
  const R = C.R; const llm = mode === "llm"; let t = text;
  if (llm) t = t.split("\u2018").join("'").split("\u2019").join("'").split("\u201c").join('"').split("\u201d").join('"');
  t = trimAscii(t);
  const n = cpLen(t);
  if (!(R.min_len <= n && n <= R.max_len)) return r(false, "length");
  if (/<[^<>\t\n\r\f\v ]+>/.test(t)) return r(false, "control_tag_leak");
  for (let i = 0; i < t.length; i++) { const ch = t[i]; if ("%@~".includes(ch) || inRanges(t.charCodeAt(i), R.bad_ws_ranges)) return r(false, "bad_chars"); }
  if (t.includes("  ")) return r(false, "bad_chars");
  const cnt = (s, c) => s.split(c).length - 1;
  if (cnt(t, '"') % 2 || cnt(t, "{") !== cnt(t, "}")) return r(false, "unbalanced");
  const phs = phNames(t); const info = sitInfo(sit);
  if (phs.some((p) => !(p in TAGS.placeholders))) return r(false, "bad_placeholder");
  const allowed = info ? info.placeholders : new Set(["name"]);
  if (phs.some((p) => !allowed.has(p))) return r(false, "placeholder_not_for_situation");
  if (phs.length !== new Set(phs).size) return r(false, "repeated_placeholder");
  if (info && !info.required.every((p) => phs.includes(p))) return r(false, "missing_required_placeholder");
  const toks = tokens(t);
  if (toks.some((w) => C.banned.has(w))) return r(false, "banned_word");
  if (!"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.!?)\"}".includes(t[t.length - 1])) return r(false, "truncated");
  if (repeatedWord(t)) return r(false, "repetition");
  if (cnt(t, "!") > 2) return r(false, "too_many_exclamations");
  const hum = TAGS.tones.humor; const bare = t.replace(/\{[A-Za-z0-9_]+\}/g, ""); const low = asciiLower(t);
  if ((hum.blocked_apps.includes(app) || matchAny(sit, hum.blocked_situations)) && C.jokes.some((j) => low.includes(j))) return r(false, "unsafe_tone");
  let dig = false; for (let i = 0; i < bare.length; i++) if (inRanges(bare.charCodeAt(i), R.digit_ranges)) { dig = true; break; }
  if (dig || ampm(bare)) return r(false, "digit_or_clock");
  if (slot !== null && slot !== undefined) { if (!(slot in R.slot_forbid)) return r(false, "unknown_slot"); } else if (!llm) return r(false, "unknown_slot");
  if (!(app in TAGS.apps)) return r(false, "unknown_app");
  if (info === null) return r(false, "unknown_situation");
  if (!(tone in TAGS.tones) && !(llm && (tone === null || tone === undefined))) return r(false, "unknown_tone");
  if (!(region in TAGS.regions) && !(llm && (region === null || region === undefined))) return r(false, "unknown_region");
  const bt = tokens(bare);
  if (slot !== null && slot !== undefined) {
    const sf = R.slot_forbid[slot];
    for (let i = 0; i < bt.length; i++) {
      const w = bt[i]; if (sf.tokens.includes(w)) return r(false, "wrong_slot");
      for (const [u, prev] of Object.entries(sf.unless_prev || {})) if (w === u && !(i > 0 && bt[i - 1] === prev)) return r(false, "wrong_slot");
    }
  }
  if (sit.startsWith("day_")) { const d = asciiLower(sit.slice(4)); if (bt.some((w) => R.weekdays.includes(w) && w !== d)) return r(false, "wrong_day"); }
  const hasTone = tone !== null && tone !== undefined; const tcfg = hasTone ? (TAGS.tones[tone] || {}) : {}; const acfg = TAGS.apps[app];
  if (hasTone) {
    if (!acfg.tones.includes(tone) || (tcfg.blocked_apps || []).includes(app) || ("allowed_apps" in tcfg && !tcfg.allowed_apps.includes(app))) return r(false, "tone_not_allowed_for_app");
    if (matchAny(sit, tcfg.blocked_situations || []) || ("allowed_situations" in tcfg && !matchAny(sit, tcfg.allowed_situations))) return r(false, "tone_not_allowed_for_situation");
  }
  if (info.apps !== null && !info.apps.includes(app)) return r(false, "situation_not_for_app");
  if (anySeq(toks, C.guilt) || (tone === "motivational" && anySeq(toks, C.pressM)) || (acfg.no_pressure && anySeq(toks, C.pressS))) return r(false, "guilt_phrase");
  if (hasTone && "max_chars" in tcfg && n > tcfg.max_chars) return r(false, "too_long_for_tone");
  if (tcfg.no_exclamation && t.includes("!")) return r(false, "exclamation_in_formal");
  if ((acfg.no_exclamation || info.severe) && t.includes("!")) return r(false, "exclamation_not_allowed");
  if (info.severe && anySeq(toks, C.sev)) return r(false, "severe_advice");
  if (tcfg.no_slang && toks.some((w) => C.slang.has(w))) return r(false, "slang_in_formal");
  if (acfg.no_medical_advice && anySeq(toks, C.med)) return r(false, "medical_advice");
  if (mode === "strict") { const why = membership(t, sit, slot, app, tone, region); if (why) return r(false, why); }
  return r(true, "ok");
}
function r(ok, reason) { return { ok, reason }; }

loadDefault();
