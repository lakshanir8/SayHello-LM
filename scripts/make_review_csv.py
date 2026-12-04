#!/usr/bin/env python3
"""Writes review/REVIEW_new_tags.csv from data/v5/review_flagged.json (lines with Tamil/Hindi words, `in`, ta, hi, festival names).
One row per unique (slot, situation, tone, region, text); `app` lists the apps that use it. Every row starts status=pending.
This script never writes status=approved. Existing reviewer decisions in the CSV are preserved on regeneration (matched by id)."""
import csv, hashlib, json, os, sys, collections
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
flag = json.load(open(os.path.join(ROOT, "data", "v5", "review_flagged.json")))
path = os.path.join(ROOT, "review", "REVIEW_new_tags.csv")
old = {}
if os.path.exists(path):
    for r in csv.DictReader(open(path, encoding="utf-8")): old[r["id"]] = r
TA = {"vanakkam", "nandri", "kaalai", "maalai", "varuga", "vaazhthukkal", "pirandha", "naal", "iniya", "meendum", "santhippom", "nanba", "karthigai", "deepam", "puthandu", "pongal"}
HI = {"namaste", "namaskaram", "suprabhat", "shubh", "sandhya", "ratri", "dhanyavaad", "badhai", "janamdin", "mubarak", "shukriya", "phir", "milenge", "swagat", "shabash", "chai", "kya", "hai", "aaj", "din", "lohri", "bihu", "bakrid", "guru", "nanak", "jayanti"}
rows = collections.OrderedDict()
for slot, app, sit, tone, region, text in flag:
    k = (slot, sit, tone, region, text)
    rows.setdefault(k, []).append(app)
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow("id slot app situation tone region text language_guess status reviewer corrected_text notes".split())
    for (slot, sit, tone, region, text), apps in rows.items():
        i = hashlib.sha1("|".join((slot, sit, tone, region, text)).encode()).hexdigest()[:10]
        words = {x.strip(".,!?\"{}'").lower() for x in text.split()}
        g = "ta" if region == "ta" or words & TA else ("hi" if region == "hi" or words & HI else "en-mix")
        o = old.get(i, {})
        w.writerow([i, slot, "|".join(apps), sit, tone, region, text, g, o.get("status", "pending"), o.get("reviewer", ""), o.get("corrected_text", ""), o.get("notes", "")])
print(len(rows), "unique rows")
