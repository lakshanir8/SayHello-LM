#!/usr/bin/env python3
"""
eval_all.py: evaluate a llama2.c model on UNSEEN prompts (prefix = 5 control tags), strict validate3.

usage: eval_all.py --bin ./run --model m.bin --tok tok1024.bin --out reports/eval.json [--per-sit 40] [--seeds 3]
Prompts come from data/v5/test_unseen.txt (lines the training set never contained). For every situation, up to
--per-sit distinct prefixes are sampled (fixed RNG seed 0, spread over regions). Each prefix is generated with seeds
1..3 at temp 0.7, top-p 0.9, 64 tokens. Reported per situation:
  raw_pass        seed 1 passes strict validation
  best_of_3       any of the 3 seeds passes
  placeholder_ok  share of outputs with no placeholder reason code
  control_leak    share of outputs with control_tag_leak
Global: blocked-tone / guilt / medical counts, severe-weather humor, novelty under two definitions, unique per 1000.
"""
import argparse, collections, json, os, random, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from validate3 import validate

PH_REASONS = {"bad_placeholder", "placeholder_not_for_situation", "repeated_placeholder", "missing_required_placeholder"}
BLOCKED = {"tone_not_allowed_for_app", "tone_not_allowed_for_situation", "unsafe_tone"}
ROOT = os.path.join(HERE, "..")

def read_lines(p):
    return [l.rstrip("\n") for l in open(p, encoding="utf-8") if l.strip()]

def split(l):
    p = l.split(" ", 5)
    return [x.strip("<>") for x in p[:5]], p[5]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default="./run"); ap.add_argument("--model", required=True); ap.add_argument("--tok", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--per-sit", type=int, default=40); ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--temp", default="0.7"); ap.add_argument("--train", default=os.path.join(ROOT, "data/v5/train.txt"))
    ap.add_argument("--val", default=os.path.join(ROOT, "data/v5/val.txt")); ap.add_argument("--unseen", default=os.path.join(ROOT, "data/v5/test_unseen.txt"))
    ap.add_argument("--old-train", default=os.path.join(ROOT, "data/train.txt")); ap.add_argument("--situations", default=""); ap.add_argument("--regions", default=""); ap.add_argument("--mode", default="strict")
    a = ap.parse_args()
    tags = json.load(open(os.path.join(ROOT, "grammar/tags.json")))
    train_t = {split(l)[1] for l in read_lines(a.train)}
    all_t = set(train_t) | {split(l)[1] for l in read_lines(a.val)} | {split(l)[1] for l in read_lines(a.unseen)}
    old_sits = {split(l)[0][2] for l in read_lines(a.old_train)}
    by_sit = collections.defaultdict(set)
    for l in read_lines(a.unseen):
        t, _ = split(l)
        if a.regions and t[4] not in a.regions.split(','): continue
        by_sit[t[2]].add(tuple(t))
    rng = random.Random(0)
    wanted = set(a.situations.split(",")) if a.situations else None
    res = {}; fails = []; uniq = set(); nov_train = nov_all = n_pass = 0
    totals = collections.Counter()
    for sit in sorted(by_sit):
        if wanted and sit not in wanted: continue
        pre = sorted(by_sit[sit]); rng.shuffle(pre)
        # spread over regions: round robin
        byr = collections.defaultdict(list)
        for p in pre: byr[p[4]].append(p)
        pick = []
        while len(pick) < a.per_sit and any(byr.values()):
            for r in sorted(byr):
                if byr[r] and len(pick) < a.per_sit: pick.append(byr[r].pop())
        c = collections.Counter(); raw = best = 0; reasons = collections.Counter()
        for t in pick:
            prefix = " ".join("<%s>" % x for x in t)
            ok_any = False
            for seed in range(1, a.seeds + 1):
                p = subprocess.run([a.bin, a.model, "-z", a.tok, "-t", a.temp, "-p", "0.9", "-n", "64", "-s", str(seed), "-i", prefix],
                                   capture_output=True, text=True)
                lines = [x for x in p.stdout.split("\n") if x.strip() and not x.startswith("achieved")]
                txt = lines[0] if lines else ""
                body = txt.strip()
                lead = " ".join("<%s>" % x for x in t)
                body = body[len(lead):].strip() if body.startswith(lead) else re.sub(r"^(\s*<[^<>\s]+>\s*){5}", "", body).strip()
                ok, r = validate(body, sit, t[1], t[0], t[3], t[4], a.mode)
                reasons[r] += 1; totals[r] += 1; totals["_n"] += 1
                if seed == 1 and ok: raw += 1
                if ok:
                    ok_any = True; n_pass += 1; uniq.add(body)
                    nov_train += body not in train_t; nov_all += body not in all_t
                elif len(fails) < 600: fails.append([sit, " ".join(t), seed, body, r])
            best += ok_any
        n = len(pick); no = sum(reasons.values())
        res[sit] = {"old": sit in old_sits, "prompts": n, "raw_pass": raw / n, "best_of_3": best / n,
                    "placeholder_ok": 1 - sum(v for k, v in reasons.items() if k in PH_REASONS) / no,
                    "control_leak": reasons.get("control_tag_leak", 0) / no, "reasons": {k: v for k, v in reasons.items() if k != "ok"}}
        print(sit, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in res[sit].items() if k != "reasons"}, flush=True)
    n_all = totals["_n"]
    summ = {
        "outputs": n_all, "pass_rate_all_seeds": n_pass / max(n_all, 1),
        "placeholder_correct": 1 - sum(v for k, v in totals.items() if k in PH_REASONS) / max(n_all, 1),
        "control_leak": totals.get("control_tag_leak", 0) / max(n_all, 1),
        "blocked_tone_outputs": sum(v for k, v in totals.items() if k in BLOCKED),
        "guilt_outputs": totals.get("guilt_phrase", 0), "medical_outputs": totals.get("medical_advice", 0),
        "severe_humor_outputs": sum(1 for f in fails if tags["situations"].get(f[0], {}).get("severe") and "<humor>" in f[1]),
        "novel_not_in_train": nov_train / max(n_pass, 1), "novel_not_in_train_val_test": nov_all / max(n_pass, 1),
        "unique_per_1000_passing": len(uniq) / max(n_pass, 1) * 1000,
        "weakest_new": min(((s, r["best_of_3"], r["raw_pass"]) for s, r in res.items() if not r["old"]), key=lambda x: x[1], default=None),
        "weakest_old": min(((s, r["best_of_3"], r["raw_pass"]) for s, r in res.items() if r["old"]), key=lambda x: x[1], default=None),
        "reason_totals": {k: v for k, v in totals.items() if k not in ("_n", "ok")},
    }
    json.dump({"settings": vars(a), "summary": summ, "per_situation": res, "fails": fails}, open(a.out, "w"), indent=1)
    print(json.dumps(summ, indent=1))

if __name__ == "__main__":
    main()
