#!/usr/bin/env python3
"""Dataset statistics and coverage checks for data/v5 (or any dir). Writes DIR/stats.json, prints coverage failures.
usage: dataset_stats.py DIR"""
import collections, json, os, sys, re
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import validate3
T = validate3.TAGS
d = sys.argv[1]
rows = []
for fn in ("train.txt", "val.txt", "test_unseen.txt"):
    for l in open(os.path.join(d, fn), encoding="utf-8"):
        p = l.rstrip("\n").split(" ", 5)
        rows.append((fn, *[x.strip("<>") for x in p[:5]], p[5]))
st = {"lines": collections.Counter(r[0] for r in rows)}
for name, idx in (("slot", 1), ("app", 2), ("situation", 3), ("tone", 4), ("region", 5)):
    st[name] = collections.Counter(r[idx] for r in rows)
st["unique_sentences"] = len({r[6] for r in rows}); st["digit_lines"] = sum(bool(re.search(r"[0-9]", re.sub(r"\{\w+\}", "", r[6]))) for r in rows)
tr = {(r[1], r[2], r[3], r[4], r[5], r[6]) for r in rows if r[0] == "train.txt"}
te = {(r[1], r[2], r[3], r[4], r[5], r[6]) for r in rows if r[0] == "test_unseen.txt"}
st["unseen_overlap_with_train"] = len(tr & te)
sents = collections.defaultdict(set); apps = collections.defaultdict(set); tod = collections.Counter(); sitapp = collections.Counter()
for fn, slot, app, sit, tone, reg, text in rows:
    sents[(sit, tone, reg)].add(text); apps[(sit, tone, reg)].add(app)
    if sit == "timeOfDay": tod[(app, slot, tone, reg)] += 1
    sitapp[(app, sit)] += 1
NEWSIT = "goalProgress streakAtRisk rewardReady appUpdated offline sessionEnd day_tuesday day_wednesday day_thursday day_monthStart day_monthEnd day_payday weather_windy weather_drizzle weather_heatwave weather_smoggy weather_pleasant holiday_karthigaiDeepam holiday_bakrid holiday_lohri holiday_bihu holiday_guruNanakJayanti".split()
fails = []
for (sit, tone, reg), s in sorted(sents.items()):
    if sit in NEWSIT and len(s) < 40: fails.append(f"sentences<40 {sit}/{tone}/{reg}: {len(s)}")
    if sit in NEWSIT and len(apps[(sit, tone, reg)]) < 3: fails.append(f"apps<3 {sit}/{tone}/{reg}: {sorted(apps[(sit, tone, reg)])}")
for app in ("health", "video", "social", "meditation", "notes", "ride"):
    for slot in T["time_slots"]:
        for tone in T["apps"][app]["tones"]:
            n = tod[(app, slot, tone, "gen")]
            if n < 60: fails.append(f"tod<60 {app}/{slot}/{tone}: {n}")
    n_sit = {s for (a, s), c in sitapp.items() if a == app and c >= 10}
    st.setdefault("new_app_situations_with_10plus", {})[app] = len(n_sit)
st["coverage_failures"] = fails
st["sentences_per_situation_tone_region"] = {f"{a}/{b}/{c}": len(v) for (a, b, c), v in sorted(sents.items())}
json.dump(st, open(os.path.join(d, "stats.json"), "w"), indent=1, default=dict)
print({k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in st.items() if k in ("lines", "tone", "region", "unique_sentences", "digit_lines", "unseen_overlap_with_train", "new_app_situations_with_10plus")})
print("coverage failures:", len(fails)); [print(" ", f) for f in fails[:60]]
