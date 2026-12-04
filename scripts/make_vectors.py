#!/usr/bin/env python3
"""Builds tests/vectors.json from the Python reference (scripts/validate3.py). Deterministic (seeded).
Cases: per-reason-code cases found by mutating real dataset lines, real failing model outputs from reports/*.json,
passing lines from the dataset, hand-written edge cases, llm-mode cases. Expected values always come from validate3.py.
  python3 scripts/make_vectors.py            write tests/vectors.json
  python3 scripts/make_vectors.py --check    exit 1 if the committed file differs (CI)"""
import collections, glob, hashlib, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, HERE)
import validate3
V = validate3.validate; T = validate3.TAGS
rnd = random.Random(7)

def load(fn):
    out = []
    for l in open(os.path.join(ROOT, "data", "v5", fn), encoding="utf-8"):
        p = l.rstrip("\n").split(" ", 5); out.append(tuple([x.strip("<>") for x in p[:5]] + [p[5]]))
    return out
train = load("train.txt"); rnd.shuffle(train)
cases = []; seen = set(); by = collections.defaultdict(list)

def add(text, sit, app, slot, tone, region, mode="strict", tag=""):
    k = (text, sit, app, slot, tone, region, mode)
    if k in seen: return
    seen.add(k); ok, why = V(text, sit, app, slot, tone, region, mode)
    c = {"text": text, "slot": slot, "app": app, "sit": sit, "tone": tone, "region": region, "mode": mode, "expected_ok": ok, "expected_reason": why}
    cases.append(c); by[why].append(c)

# 1. passing lines from the dataset (real grammar lines), spread over situations
per = collections.Counter()
for slot, app, sit, tone, region, text in train:
    if per[sit] < 3 and len(cases) < 160: per[sit] += 1; add(text, sit, app, slot, tone, region)
# 2. mutations of dataset lines
GUILT = T["text_rules"]["guilt_phrases"]; MED = T["text_rules"]["medical_words"]; SL = T["text_rules"]["slang_formal"]; BAN = T["text_rules"]["banned_words"]
def mutate(row):
    slot, app, sit, tone, region, text = row
    yield text + "!!!", sit, app, slot, tone, region
    yield text + " 5", sit, app, slot, tone, region
    yield "<x> " + text, sit, app, slot, tone, region
    yield text.replace("{name}", "{nme}"), sit, app, slot, tone, region
    yield text.replace("{name}", "{name} {name}"), sit, app, slot, tone, region
    yield text.replace("{name}", "{days}"), sit, app, slot, tone, region
    yield text + " " + rnd.choice(BAN), sit, app, slot, tone, region
    yield text + ". " + rnd.choice(GUILT), sit, app, slot, tone, region
    yield text + ". " + rnd.choice(MED), sit, app, slot, tone, region
    yield text + ". " + rnd.choice(SL), sit, app, slot, tone, region
    yield text + " haha", sit, app, slot, tone, region
    yield text[:-3], sit, app, slot, tone, region
    yield text + " and then some more words to make it far too long for any greeting at all", sit, app, slot, tone, region
    yield text + "  x", sit, app, slot, tone, region
    yield text + ' "', sit, app, slot, tone, region
    yield text + " go go go", sit, app, slot, tone, region
    yield text + " at 5 pm", sit, app, slot, tone, region
    yield text, sit, app, rnd.choice(["morning", "afternoon", "evening", "night", "lateNight", "anytime"]), tone, region
    yield text, sit, app, "dawn", tone, region
    yield text, sit, "nosuch", slot, tone, region
    yield text, "nosuch", app, slot, tone, region
    yield text, sit, app, slot, "nosuch", region
    yield text, sit, app, slot, tone, "xx"
    yield text, sit, rnd.choice(list(T["apps"])), slot, rnd.choice(list(T["tones"])), region
    yield text, rnd.choice(list(T["situations"])), app, slot, tone, region
    yield text, sit, app, slot, rnd.choice(list(T["tones"])), region
    yield text + " Monday", sit, app, slot, tone, region
    yield text.replace("{name}", "{temp}"), sit, app, slot, tone, region
    yield "Good morning, {name}. Take care", sit, app, slot, tone, region
    yield text.upper(), sit, app, slot, tone, region
    yield text + ".", sit, app, slot, tone, region
for row in train[:700]:
    for m in mutate(row): add(*m)
# severe / calm / apps variants
for sit in ("weather_storm", "weather_heatwave", "weather_smoggy"):
    for t in ("Stormy skies, {name}! Stay safe", "Very hot, {name}. Stay indoors", "Hazy air, {name}. Take care", "Hot day, {name}. Stay hydrated", "Heat, {name}. Why not laugh lol"):
        for tone in ("plain", "humor"):
            add(t, sit, "generic", "anytime", tone, "gen")
for app in ("health", "meditation", "ride", "social", "finance"):
    for t in ("Good morning, {name}. Take a slow breath", "Good morning, {name}! Take a slow breath", "Good morning, {name}. You should take a dose", "Good morning, {name}. They are waiting on you", "Good morning, {name}. Watch your diet"):
        for tone in ("plain", "humor", "formal", "short"):
            add(t, "timeOfDay", app, "morning", tone, "gen")
for sit in ("weather_storm", "weather_heatwave", "weather_smoggy"):
    for adv in ("Stay indoors", "Stay inside", "Stay home", "Step outside", "Avoid the roads", "Seek shelter", "Please travel less", "Drive with care"):
        add("Rough weather, {name}. " + adv, sit, "generic", "anytime", "plain", "gen")
# 3. real failing model outputs from reports/*.json
real_fail = 0
for fn in sorted(glob.glob(os.path.join(ROOT, "reports", "*.json")) + glob.glob(os.path.join(ROOT, "reports", "*", "*.json"))):
    try: d = json.load(open(fn))
    except Exception: continue
    for f in (d.get("fails") or []) if isinstance(d, dict) else []:
        if real_fail >= 60: break
        if isinstance(f, list) and len(f) >= 2 and isinstance(f[1], str):
            add(f[1], "timeOfDay", rnd.choice(T["legacy_apps"]), f[0], "plain", "gen", tag="real_model_output"); real_fail += 1
# 4. edge cases
E = [("Good morning, {name}. Let's plan your day", "timeOfDay", "books", "morning", "plain", "gen")]
base = E[0][0]
edge = ["", " ", "  " + base, base + "   ", "\t" + base, base + "\n", "Caf\u00e9 morning, {name}. Let's plan your day", "Good morning, {name}. \u0915\u0932 \u0938\u092e\u092f", "Good morning, {name}. \u0ba8\u0ba9\u0bcd\u0bb1\u0bbf",
        "Good morning, {name}. Let's plan your day \U0001F600", "Good morning, {{name}}. Let's plan your day", "Good morning, {name. Let's plan your day", "Good morning, name}. Let's plan your day",
        "{name}", "Hi {name}", "x" * 200, "Diet {name} dieting", "Die, {name}. Good morning", "Dies {name}. Good morning plan", "Good morning, {name}. Ready for a fat chance?", "Good morning, {name}. Let\u2019s plan your day",
        "GOOD MORNING, {name}. LET'S PLAN YOUR DAY", "good morning, {name}. let's plan your day", "Good morning,{name}. Let's plan your day", "Good morning, {name}. Let's plan your day.", "Good morning, {name}. Let's plan your day?",
        "Good morning, {name}. Let's plan your day)", 'Good morning, {name}. "Let\'s" plan your day', 'Good morning, {name}. "Let\'s plan your day', "Good morning, {name}. Let's plan your day\u00a0", "\u00a0Good morning, {name}. Let's plan your day",
        "Good morning, {name}. Let's plan your day\u200b", "Good\u2003morning, {name}. Let's plan your day", "Good morning, {name}. Let's plan your day %", "Good morning, {name}. Let's plan your day @", "Good morning, {name}. Let's plan your day ~",
        "Good morning, {name}. Let's plan your day <b>", "Good morning, {name}. Let's plan your day <>", "Good morning, {name}. Let's plan your day \u0967", "Good morning, {name}. Let's plan your day \uff15",
        "Good morning, {name}. Let's plan your day a.m.", "Good morning, {name}. Let's plan your day am", "Good morning, {name}. amazing day", "Good morning, {name}. Let's, let's, let's plan",
        "Good morning, {name}. Let's let's let's plan", "Good morning, {name}. Don't lose your streak", "Good morning, {name}. Dont lose it", "Good morning, {name}. don\u2019t lose it", "Good morning, {name}. Last chance!",
        "Good morning, {name}. Lastly, a chance", "Good morning, {name}. {days} days", "Good morning, {name}. {Name}", "Good morning, {name}. {}", "Good morning, {name}. {name}{name}"]
for e in edge:
    for (slot, app, sit, tone, region) in (("morning", "books", "timeOfDay", "plain", "gen"), ("anytime", "finance", "streak", "formal", "gen")):
        add(e, sit, app, slot, tone, region)
# 5. llm mode
llm = []
for row in train[700:760]:
    slot, app, sit, tone, region, text = row; llm.append((text, sit, app, slot, tone, region))
    llm.append((text.replace("'", "\u2019"), sit, app, slot, tone, region)); llm.append((text + " 7", sit, app, slot, tone, region))
    llm.append((text, sit, app, None, None, None)); llm.append((" " + text + " ", sit, app, slot, tone, region))
    llm.append((text + " Let's rest", sit, app, slot, tone, region))
for (text, sit, app, slot, tone, region) in llm: add(text, sit, app, slot, tone, region, "llm")
for tone_slot in (("morning", "plain"), ("night", "humor")):
    add("Hello, {name}. New words nobody planned", "timeOfDay", "music", tone_slot[0], tone_slot[1], "gen", "llm")
# make sure every code has >= 8 cases
need = [c for c in T["rule_order"]]
final = []
caps = collections.Counter()
for c in cases:
    k = c["expected_reason"]
    if k != "ok" and caps[k] >= 14 and c["text"] not in ("", " "): continue
    caps[k] += 1; final.append(c)
cnt = collections.Counter(c["expected_reason"] for c in final)
missing = {k: cnt.get(k, 0) for k in need if cnt.get(k, 0) < 8}
out = {"grammar_version": 2, "validator": "validate3", "tags_sha256": hashlib.sha256(open(os.path.join(ROOT, "grammar", "tags.json"), "rb").read()).hexdigest(),
       "grammar_sha256": hashlib.sha256(open(os.path.join(ROOT, "grammar", "grammar.json"), "rb").read()).hexdigest(), "cases": final}
text = json.dumps(out, indent=0, ensure_ascii=False) + "\n"
path = os.path.join(ROOT, "tests", "vectors.json")
if "--check" in sys.argv: sys.exit(0 if open(path, encoding="utf-8").read() == text else 1)
os.makedirs(os.path.dirname(path), exist_ok=True); open(path, "w", encoding="utf-8").write(text)
print(len(final), "cases; ok:", sum(c["expected_ok"] for c in final), "llm:", sum(c["mode"] == "llm" for c in final), "real model outputs:", real_fail)
print("codes below 8:", missing)
print(dict(cnt))
