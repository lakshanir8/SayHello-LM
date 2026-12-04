#!/usr/bin/env python3
"""
validate3: strict, grammar-aware validator for SayHello-LM greetings (tags_version 2).
Rules and lists come from grammar/tags.json; line membership comes from grammar/grammar.json.
scripts/validate2.py (the v3 validator) is kept unchanged.

validate(text, sit="timeOfDay", app="generic", slot=None, tone="plain", region="gen", mode="strict") -> (ok, reason)

Rule order (first failing rule wins; same order in validators/js and validators/kotlin; also tags.json "rule_order"):
  length, control_tag_leak, bad_chars, unbalanced, bad_placeholder, placeholder_not_for_situation,
  repeated_placeholder, missing_required_placeholder, banned_word, truncated, repetition,
  too_many_exclamations, unsafe_tone, digit_or_clock, unknown_slot, unknown_app, unknown_situation,
  unknown_tone, unknown_region, wrong_slot, wrong_day, tone_not_allowed_for_app,
  tone_not_allowed_for_situation, situation_not_for_app, guilt_phrase, too_long_for_tone,
  exclamation_in_formal, exclamation_not_allowed, severe_advice, slang_in_formal, medical_advice,
  then (strict mode only) opener_not_for_slot, tail_not_for_slot, form_not_in_grammar, template_not_in_grammar

Modes: strict (all rules incl. grammar membership, default), llm (no membership; curly quotes normalised;
slot/tone/region may be None and then their checks are skipped), content (strict without membership; used
by build_grammar.py for the `in` literals).

Portability: no regex word boundaries, no lookbehind, no Unicode property classes. Words are tokens: runs of
ASCII letters or any non-ASCII character, lowercased (ASCII only), split on everything else (apostrophes
normalised first). Phrases match as contiguous token sequences. Length counts code points.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TAGS = json.load(open(os.path.join(HERE, "..", "grammar", "tags.json"), encoding="utf-8"))
_gp = os.path.join(HERE, "..", "grammar", "grammar.json")
GRAMMAR = json.load(open(_gp, encoding="utf-8")) if os.path.exists(_gp) else {"rules": [], "openers": {}, "slot_bodies": {}, "app_tails": {}}
R = TAGS["text_rules"]
TAG_RE = re.compile(r"<[^<>\t\n\r\f\v ]+>")
PH_RE = re.compile(r"\{[A-Za-z0-9_]+\}")
PH_NAME = re.compile(r"\{([A-Za-z0-9_]+)\}")
TRIM = " \t\r\n"


def is_letter(c):
    o = ord(c)
    return (65 <= o <= 90) or (97 <= o <= 122) or o > 127


def tokens(s):
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    out, cur = [], []
    for c in s:
        if is_letter(c):
            o = ord(c)
            cur.append(chr(o + 32) if 65 <= o <= 90 else c)
        elif cur:
            out.append("".join(cur)); cur = []
    if cur: out.append("".join(cur))
    return out


def has_seq(toks, seq):
    n = len(seq)
    for i in range(len(toks) - n + 1):
        if toks[i:i + n] == seq: return True
    return False


def phrases(lst): return [tokens(p) for p in lst]
BANNED = set(R["banned_words"]); SLANG = set(R["slang_formal"])
GUILT = phrases(R["guilt_phrases"]); PRESS_M = phrases(R["pressure_words_motivational"])
PRESS_S = phrases(R["pressure_words_social"]); MED = phrases(R["medical_words"]); SEV = phrases(R["severe_advice_phrases"])
JOKES = [j.lower() for j in R["joke_markers"]]


def any_seq(toks, plist): return any(has_seq(toks, p) for p in plist)


def in_ranges(o, rs):
    for a, b in rs:
        if a <= o <= b: return True
    return False


def match_any(v, pats):
    for p in pats:
        if p.endswith("*"):
            if v.startswith(p[:-1]): return True
        elif v == p: return True
    return False


def ascii_lower(s): return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def sit_info(sit):
    s = TAGS["situations"].get(sit)
    if s is None: return None
    ph = s.get("placeholders")
    if ph is None:
        ph = ["name"]
        for g, d in TAGS["situation_group_defaults"].items():
            if match_any(sit, [g]): ph = d["placeholders"]
    return {"placeholders": set(ph), "required": set(s.get("required", [])), "apps": s.get("apps"), "severe": bool(s.get("severe"))}


def is_wc(c): return c.isascii() and (c.isalnum() or c == "_")


def repeated_word(t):
    p = t.split(" ")
    for i in range(len(p) - 2):
        a = p[i]; j = 0
        while j < len(a) and not is_wc(a[j]): j += 1
        a = a[j:]
        c = p[i + 2]; k = len(c)
        while k > 0 and not is_wc(c[k - 1]): k -= 1
        c = c[:k]; b = p[i + 1]
        if a and b and c and all(is_wc(x) for x in a + b + c) and ascii_lower(a) == ascii_lower(b) == ascii_lower(c):
            return True
    return False


def ampm(bare):
    if any(x in ("am", "pm") for x in tokens(bare)): return True
    low = ascii_lower(bare)
    for nd in ("a.m.", "p.m."):
        i = low.find(nd)
        while i >= 0:
            if i == 0 or not is_letter(low[i - 1]): return True
            i = low.find(nd, i + 1)
    return False


# ---------------- grammar membership ----------------
_cache = {}


def resolve(ref, slot, app):
    kind, name = ref[1:].split(".", 1)
    v = GRAMMAR[kind][name]
    if isinstance(v, dict):
        v = v.get(slot) if slot in v else v.get(app, [])
        if v is None: v = []
    return v


def expand_lists(items, slot, app):
    out = []
    for x in items:
        out.extend(resolve(x, slot, app) if x.startswith("$") else [x])
    return out


def rule_matches(w, sit, slot, app, tone, region):
    return (sit in w["sit"] and slot in w["slot"] and tone in w["tone"] and region in w["region"]
            and ("app" not in w or app in w["app"]))


def expand_rule(r, slot, app):
    if "lines" in r: return list(r["lines"])
    Ls = expand_lists(r["L"], slot, app); Ts = expand_lists(r["T"], slot, app); Fs = r["forms"]; out = []
    order = r["loop"]
    import itertools
    pools = {"L": Ls, "F": Fs, "T": Ts}
    for combo in itertools.product(*[pools[c] for c in order]):
        d = dict(zip(order, combo))
        out.append(Fs[0] and d["F"].replace("{L}", d["L"]).replace("{T}", d["T"]))
    return out


def rules_for(sit, slot, app, tone, region):
    return [r for r in GRAMMAR["rules"] if rule_matches(r["where"], sit, slot, app, tone, region)]


def line_set(sit, slot, app, tone, region):
    k = (sit, slot, app, tone, region)
    if k not in _cache:
        s = set()
        for r in rules_for(*k): s.update(expand_rule(r, slot, app))
        _cache[k] = s
    return _cache[k]


def membership(t, sit, slot, app, tone, region):
    if t in line_set(sit, slot, app, tone, region): return None
    if sit != "timeOfDay": return "template_not_in_grammar"
    rs = [r for r in rules_for(sit, slot, app, tone, region) if "lines" not in r]
    best = "form_not_in_grammar"
    allop = set()
    for kind, v in GRAMMAR["openers"].items():
        if isinstance(v, dict):
            for x in v.values(): allop.update(x)
        else: allop.update(v)
    for r in rs:
        Ls = expand_lists(r["L"], slot, app); Ts = set(expand_lists(r["T"], slot, app))
        for f in r["forms"]:
            if "{T}" in f:
                pre, suf = f.split("{T}", 1)
            else: pre, suf = f, ""
            for L in Ls:
                p2 = pre.replace("{L}", L); s2 = suf.replace("{L}", L)
                if t.startswith(p2) and t.endswith(s2) and len(t) >= len(p2) + len(s2):
                    mid = t[len(p2):len(t) - len(s2)] if s2 else t[len(p2):]
                    if mid in Ts: return None
                    best = "tail_not_for_slot"
    if best == "tail_not_for_slot": return best
    for r in rs:
        for f in r["forms"]:
            pre = f.split("{T}", 1)[0] if "{T}" in f else f
            for L in allop:
                if t.startswith(pre.replace("{L}", L)) and L not in expand_lists(r["L"], slot, app):
                    return "opener_not_for_slot"
    return best


def validate(text, sit="timeOfDay", app="generic", slot=None, tone="plain", region="gen", mode="strict"):
    llm = mode == "llm"
    t = text
    if llm:
        t = t.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    t = t.strip(TRIM)
    if not R["min_len"] <= len(t) <= R["max_len"]: return False, "length"
    if TAG_RE.search(t): return False, "control_tag_leak"
    if any(c in "%@~" or in_ranges(ord(c), R["bad_ws_ranges"]) for c in t) or "  " in t: return False, "bad_chars"
    if t.count('"') % 2 or t.count("{") != t.count("}"): return False, "unbalanced"
    phs = PH_NAME.findall(t); info = sit_info(sit)
    if any(p not in TAGS["placeholders"] for p in phs): return False, "bad_placeholder"
    allowed = info["placeholders"] if info else {"name"}
    if any(p not in allowed for p in phs): return False, "placeholder_not_for_situation"
    if len(phs) != len(set(phs)): return False, "repeated_placeholder"
    if info and not info["required"].issubset(phs): return False, "missing_required_placeholder"
    toks = tokens(t)
    if any(w in BANNED for w in toks): return False, "banned_word"
    if t[-1] not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.!?)\"}": return False, "truncated"
    if repeated_word(t): return False, "repetition"
    if t.count("!") > 2: return False, "too_many_exclamations"
    hum = TAGS["tones"]["humor"]
    bare = PH_RE.sub("", t)
    low = ascii_lower(t)
    if (app in hum["blocked_apps"] or match_any(sit, hum["blocked_situations"])) and any(j in low for j in JOKES): return False, "unsafe_tone"
    if any(in_ranges(ord(c), R["digit_ranges"]) for c in bare) or ampm(bare): return False, "digit_or_clock"
    if slot is not None:
        if slot not in R["slot_forbid"]: return False, "unknown_slot"
    elif not llm: return False, "unknown_slot"
    if app not in TAGS["apps"]: return False, "unknown_app"
    if info is None: return False, "unknown_situation"
    if tone not in TAGS["tones"] and not (llm and tone is None): return False, "unknown_tone"
    if region not in TAGS["regions"] and not (llm and region is None): return False, "unknown_region"
    btoks = tokens(bare)
    if slot is not None:
        sf = R["slot_forbid"][slot]
        for i, w in enumerate(btoks):
            if w in sf["tokens"]: return False, "wrong_slot"
            for u, prev in sf.get("unless_prev", {}).items():
                if w == u and not (i > 0 and btoks[i - 1] == prev): return False, "wrong_slot"
    if sit.startswith("day_"):
        d = ascii_lower(sit[4:])
        if any(w in R["weekdays"] and w != d for w in btoks): return False, "wrong_day"
    tcfg = TAGS["tones"].get(tone, {}); acfg = TAGS["apps"][app]
    if tone is not None:
        if tone not in acfg["tones"] or app in tcfg.get("blocked_apps", []) or ("allowed_apps" in tcfg and app not in tcfg["allowed_apps"]):
            return False, "tone_not_allowed_for_app"
        if match_any(sit, tcfg.get("blocked_situations", [])) or ("allowed_situations" in tcfg and not match_any(sit, tcfg["allowed_situations"])):
            return False, "tone_not_allowed_for_situation"
    if info["apps"] is not None and app not in info["apps"]: return False, "situation_not_for_app"
    if any_seq(toks, GUILT) or (tone == "motivational" and any_seq(toks, PRESS_M)) or (acfg.get("no_pressure") and any_seq(toks, PRESS_S)):
        return False, "guilt_phrase"
    if tone is not None and "max_chars" in tcfg and len(t) > tcfg["max_chars"]: return False, "too_long_for_tone"
    if tcfg.get("no_exclamation") and "!" in t: return False, "exclamation_in_formal"
    if (acfg.get("no_exclamation") or info["severe"]) and "!" in t: return False, "exclamation_not_allowed"
    if info["severe"] and any_seq(toks, SEV): return False, "severe_advice"
    if tcfg.get("no_slang") and any(w in SLANG for w in toks): return False, "slang_in_formal"
    if acfg.get("no_medical_advice") and any_seq(toks, MED): return False, "medical_advice"
    if mode == "strict":
        why = membership(t, sit, slot, app, tone, region)
        if why: return False, why
    return True, "ok"


if __name__ == "__main__":
    import collections
    mode = sys.argv[2] if len(sys.argv) > 2 else "strict"
    c = collections.Counter(); n = 0
    for line in open(sys.argv[1], encoding="utf-8"):
        p = line.rstrip("\n").split(" ", 5)
        if len(p) < 6: continue
        s, a, si, to, rg = [x.strip("<>") for x in p[:5]]
        ok, why = validate(p[5], si, a, s, to, rg, mode); c[why] += 1; n += 1
    print(n, dict(c))
