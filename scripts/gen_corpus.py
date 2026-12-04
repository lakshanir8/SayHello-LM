#!/usr/bin/env python3
"""
Dataset generator. Reads grammar/grammar.json (rules) and grammar/tags.json (registry).
  python3 scripts/gen_corpus.py --legacy --out DIR     v3/v4 grammar only, validate2; output is byte-identical to data/*.txt
  python3 scripts/gen_corpus.py --out data/v5          v5 grammar, validate3 strict, all apps/tones/regions
  --approved-only   drop lines with Tamil/Hindi/festival words unless review/REVIEW_new_tags.csv marks them approved
  --hold N          hold-out percent for val+unseen (default 35, same hash rule as v3)
"""
import argparse, collections, csv, hashlib, itertools, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
import validate2, validate3
from validate3 import GRAMMAR, TAGS, expand_rule, rule_matches, match_any
SLOTS = TAGS["time_slots"]
REVIEW_MARKERS = None


def tone_ok(app, sit, tone):
    a = TAGS["apps"][app]; t = TAGS["tones"][tone]
    if tone not in a["tones"] or app in t.get("blocked_apps", []): return False
    if "allowed_apps" in t and app not in t["allowed_apps"]: return False
    if match_any(sit, t.get("blocked_situations", [])): return False
    if "allowed_situations" in t and not match_any(sit, t["allowed_situations"]): return False
    s = TAGS["situations"].get(sit, {})
    return not ("apps" in s and app not in s["apps"])


def rows(legacy, stats):
    apps_all = TAGS["legacy_apps"] if legacy else list(TAGS["apps"])
    rs = [r for r in GRAMMAR["rules"] if (r["v"] == 1 or not legacy)]
    tod = [r for r in rs if r["where"]["sit"] == ["timeOfDay"]]
    for slot in SLOTS:
        for app in apps_all:
            for tone in TAGS["tones"]:
                for region in ("gen", "ta", "hi"):
                    for r in tod:
                        w = r["where"]
                        if slot in w["slot"] and app in w.get("app", apps_all) and tone in w["tone"] and region in w["region"]:
                            if legacy and tone == "humor" and app == "finance": continue
                            if not legacy and not tone_ok(app, "timeOfDay", tone):
                                continue
                            for text in expand_rule(r, slot, app): yield slot, app, "timeOfDay", tone, region, text
    for r in rs:
        w = r["where"]
        if w["sit"] == ["timeOfDay"]: continue
        sit, tone, region, slot = w["sit"][0], w["tone"][0], w["region"][0], w["slot"][0]
        apps = [a for a in apps_all if a in w.get("app", apps_all)]
        if legacy: apps = [a for a in apps if not (tone == "humor" and a == "finance")]
        else: apps = [a for a in apps if tone_ok(a, sit, tone)]
        lines = r["lines"] if "lines" in r else expand_rule(r, slot, None)
        for text in lines:
            for a in apps: yield slot, a, sit, tone, region, text


def all_rows(legacy, drops):
    seen = set()
    for slot, a, sit, tone, region, text in rows(legacy, None):
        if legacy: ok, why = validate2.validate(text, sit, a, slot)
        else: ok, why = validate3.validate(text, sit, a, slot, tone, region, "strict")
        if not ok: drops[why] += 1; drops["_ex_" + why] = (slot, a, sit, tone, region, text); continue
        key = (slot, a, sit, tone, region, text)
        if key in seen: continue
        seen.add(key); yield key


def split(text, sit): return int(hashlib.md5((sit + text).encode()).hexdigest(), 16) % 100


def line_id(r): return hashlib.sha1("|".join(r).encode()).hexdigest()[:10]


def review_markers():
    # tokens that are not plain English: Hindi/Tamil words and festival names
    toks = set()
    for r in GRAMMAR["rules"]:
        w = r["where"]
        if w["region"][0] in ("ta", "hi", "in") or w["sit"][0].startswith("holiday_"):
            pass
    return toks


NON_EN = None


def non_english_words(rows_):
    """Words that appear in ta/hi/in lines or festival lines and never in gen non-holiday lines."""
    en = set(); cand = collections.Counter()
    for slot, a, sit, tone, region, text in rows_:
        tk = validate3.tokens(text.replace("{", " ").replace("}", " "))
        if region == "gen" and not sit.startswith("holiday_"): en.update(tk)
    return en


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legacy", action="store_true"); ap.add_argument("--out", required=True)
    ap.add_argument("--hold", type=int, default=35); ap.add_argument("--approved-only", action="store_true")
    a = ap.parse_args()
    drops = collections.Counter()
    data = list(all_rows(a.legacy, drops))
    approved = set()
    if a.approved_only:
        for rw in csv.DictReader(open(os.path.join(ROOT, "review", "REVIEW_new_tags.csv"), encoding="utf-8")):
            if rw["status"] == "approved": approved.add(rw["id"])
    en = non_english_words(data); tr, va, te = [], [], []; flagged = []
    for slot, ap_, sit, tone, region, text in data:
        needs = region in ("ta", "hi", "in") or sit.startswith("holiday_") and sit not in ("holiday_newYear", "holiday_christmas", "holiday_eid") \
            or any(w not in en for w in validate3.tokens(text.replace("{", " ").replace("}", " ")))
        if not a.legacy and needs:
            flagged.append((slot, ap_, sit, tone, region, text))
            if a.approved_only and line_id((slot, ap_, sit, tone, region, text)) not in approved: continue
        line = f"<{slot}> <{ap_}> <{sit}> <{tone}> <{region}> {text}"
        h = split(text, sit)
        (tr if h >= a.hold else (va if h < a.hold // 4 else te)).append(line)
    random.seed(1); random.shuffle(tr)
    os.makedirs(a.out, exist_ok=True)
    for fn, ls in (("train.txt", tr), ("val.txt", va), ("test_unseen.txt", te)):
        open(os.path.join(a.out, fn), "w", encoding="utf-8").write("\n".join(ls) + "\n")
    print(len(tr), len(va), len(te), "drops:", {k: v for k, v in drops.items() if not k.startswith("_ex_")})
    if not a.legacy:
        json.dump({"drops": {k: v for k, v in drops.items() if not k.startswith("_ex_")},
                   "drop_examples": {k[4:]: v for k, v in drops.items() if k.startswith("_ex_")}}, open(os.path.join(a.out, "drops.json"), "w"), indent=1)
        with open(os.path.join(a.out, "review_flagged.json"), "w") as f:
            json.dump([list(x) for x in flagged], f)


if __name__ == "__main__": main()
