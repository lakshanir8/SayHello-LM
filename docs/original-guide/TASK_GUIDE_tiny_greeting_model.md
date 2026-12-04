# AGENT TASK: Train, Evaluate and Ship a Tiny Greeting Model (llama2.c)

You are an autonomous coding agent. Complete this task end to end without asking the user questions, unless a rule in section 3 says to stop and ask.

**Goal:** train a roughly 1 MB (about 293K parameter) language model with Andrej Karpathy's `llama2.c` that writes short app greetings from control tags, prove it works with an automated evaluation, and deliver it safely behind a validator and a template fallback.

**Why this design:** a model this small cannot follow instructions. It only learns the patterns in the dataset. Rules decide the situation, the model proposes wording, the validator checks it, and the template packs are the fallback. The model must never be a single point of failure.

---

## 1. Inputs you will be given

Look for these in the project folder. If any is missing, see section 3.

| File | Purpose |
|---|---|
| `greeting-dataset/train.txt` | Training lines (about 25,000) |
| `greeting-dataset/val.txt` | Validation lines (about 770) |
| `greeting-dataset/dataset_all.jsonl` | Same data with fields (`slot, app, sit, tone, region, text`) |
| `greeting-dataset/build_dataset.py` | Dataset generator (do not change its content rules) |
| `greeting-dataset/prepare_for_llama2c.py` | Converts the dataset into llama2.c shards and a tokenizer |
| `greeting-dataset/seed_custom.jsonl` | Optional user lines merged by `build_dataset.py` |

### Line format

```
<slot> <app> <situation> <tone> <region> Greeting text with {name}
```

Example:

```
<evening> <books> <timeOfDay> <humor> <in> Good evening, {name}. Chai and one more chapter?
```

| Field | Values |
|---|---|
| slot | `morning, afternoon, evening, night, lateNight, anytime` |
| app | `generic, books, fitness, shopping, finance, music, learning, food, productivity, games, news, travel` |
| situation | `timeOfDay, firstVisit, returning, streak, streakBroken, resume, completed, milestone, goalReached, count, birthday, briefing, day_*, weather_*, holiday_*` |
| tone | `plain, humor` |
| region | `gen, in` |

Allowed placeholders: `{name} {appName} {count} {days} {percent} {resumeTitle} {justCompleted} {milestone}`.

---

## 2. Final deliverables

Produce all of these under `greeting-model/` (create it):

```
greeting-model/
  model/
    model.bin               # float32 export, about 1.2 MB
    model_q8.bin            # optional int8 export, about 0.3 MB (only if it works)
    tokenizer.bin           # for run.c
    tok1024.model           # SentencePiece model (Python side)
    ckpt.pt                 # best checkpoint (keep, but do not commit if large)
  scripts/
    eval_model.py           # automated evaluation (section 8)
    export_pack.py          # batch-generates greeting packs (section 10)
    validate.py             # validator used by eval and export (section 7)
  generated/
    packs/                  # generated greeting packs (JSON), filtered by the validator
  reports/
    train.log               # full training log
    eval.json               # machine-readable evaluation results
    REPORT.md               # human summary (template in section 13)
  runtime/
    validator.js            # runtime validator for web (section 7)
    Validator.kt            # runtime validator for Android (section 7)
    INTEGRATION.md          # how the app should call model, validator, fallback (section 11)
```

The task is **done** only when every item in the checklist in section 14 passes.

---

## 3. Rules and stop conditions

**Decide on your own (do not ask):** hyperparameters, file locations, retry strategies, fixing code errors, installing Python packages, switching CPU/GPU, re-running training.

**Stop and ask the user only if:**
1. `train.txt`, `val.txt`, or `prepare_for_llama2c.py` cannot be found anywhere in the project.
2. There is less than 4 GB of free disk space and PyTorch cannot be installed in a CPU-only form.
3. The evaluation targets in section 8 still fail after the full tuning loop in section 9 (three rounds).
4. A fix would require changing the dataset's meaning (see "Never do" below).

**Never do:**
- Never edit the content of `train.txt`, `val.txt`, or the seed lists to make metrics look better. You may regenerate the dataset only by running `build_dataset.py` unchanged or after adding rows to `seed_custom.jsonl`.
- Never remove the safety rules in the data: no humor for `finance`, no humor for religious or cultural holidays, no real news content.
- Never claim a metric you did not measure. Every number in `REPORT.md` must come from `eval.json` or the log.
- Never ship the model without the validator and the template fallback.
- Never modify files outside the project folder and the `llama2.c` checkout.
- Never commit `ckpt.pt`, `data/*.bin`, or other large artifacts to git. Add them to `.gitignore`.

**Long-running commands:** commands over about 5 minutes (training) must run in the background with output redirected to a log file, then be polled. Example: `nohup python train.py ... > reports/train.log 2>&1 &` and then check `tail -n 20 reports/train.log` periodically. If your shell kills background jobs when a call ends, run training in chunks with `--init_from=resume`.

---

## 4. Phase 1: Environment

1. Detect the OS. On Windows, use WSL2 (Ubuntu) or Google Colab. `make run` needs a C compiler (`gcc` or `clang`).
2. Check free disk space: `df -h .`. PyTorch needs about 1 to 2 GB (CPU wheel) and much more with CUDA wheels.
3. Detect a GPU: `nvidia-smi`. If there is one, use `--device=cuda`. Otherwise use `--device=cpu`.
4. Clone and install:

```bash
git clone https://github.com/karpathy/llama2.c
cd llama2.c
python3 -m venv .venv && source .venv/bin/activate
pip install numpy sentencepiece tqdm requests
pip install torch          # CPU-only wheel if there is no GPU and disk is tight:
                           # pip install torch --index-url https://download.pytorch.org/whl/cpu
make run
```

5. **Do not** install from the repo's `requirements.txt`. Its pinned versions often fail on current Python.
6. Verify: `python -c "import torch, sentencepiece, numpy; print(torch.__version__)"` and `ls -l run`.

**If `import torch` fails or the disk fills up:** free space (`pip cache purge`), use the CPU-only wheel, or switch to a cloud runtime (Colab). Record what you did in `REPORT.md`.

---

## 5. Phase 2: Prepare data and tokenizer

```bash
cp ../greeting-dataset/train.txt ../greeting-dataset/val.txt ../greeting-dataset/prepare_for_llama2c.py .
python prepare_for_llama2c.py --vocab_size 1024
python tokenizer.py -t data/tok1024.model
```

Expected results (verify them; they were measured on the shipped dataset):

| Check | Expected |
|---|---|
| `data/tok1024.model` and `data/tok1024.bin` exist | yes |
| `data/tok1024/shard00.bin` (validation) and `shard01.bin` (training) exist | yes |
| Average tokens per line | about 28 |
| Longest line | 52 tokens or fewer (must be 64 or fewer) |
| Control prefix tokenization | each tag becomes about 3 tokens, for example `['▁<', 'evening', '>']` |

### Facts about llama2.c that this setup depends on (do not break them)

1. With `--vocab_source=custom`, `train.py` reads every `*.bin` in `data/tok{vocab_size}/`, uses the **first file (shard00) as validation** and the rest as training. At least two shards must exist.
2. Shards are raw `uint16` token streams. Every greeting starts with the BOS token (id 1). There is no EOS in the stream.
3. `run.c` stops generating when the model emits BOS, so one greeting equals one sequence.
4. `run.c` prepends BOS to the prompt itself. Do not add it to the prompt string.
5. **Do not register the control tags as SentencePiece `user_defined_symbols`.** `run.c` builds tokens by merging pieces and may never reach custom symbols. The control tags are learned as ordinary pieces, which is fine.
6. Why vocab 1024 and not 512: with `byte_fallback=True`, 256 slots go to byte tokens, so 512 leaves only about 184 merges and lines average about 37 tokens. 1024 averages about 28 and compresses better.
7. `max_seq_len` must be at least the longest line (52 tokens) and `run -n` is capped at `max_seq_len`. Use 64.

---

## 6. Phase 3: Train

Model: `dim=64, n_layers=5, n_heads=8, n_kv_heads=4, multiple_of=4, vocab=1024`. This is about 292,800 parameters, which is 1.17 MB as float32 and 0.29 MB as int8.

```bash
python train.py --out_dir=out_greet --device=cpu --compile=False --dtype=float32 \
  --vocab_source=custom --vocab_size=1024 \
  --dim=64 --n_layers=5 --n_heads=8 --n_kv_heads=4 --multiple_of=4 --max_seq_len=64 \
  --batch_size=128 --gradient_accumulation_steps=1 \
  --learning_rate=1e-3 --dropout=0.1 --weight_decay=0.01 --beta2=0.99 \
  --warmup_iters=200 --max_iters=3000 --eval_interval=200 --eval_iters=50 \
  > ../greeting-model/reports/train.log 2>&1
```

- GPU: change `--device=cpu` to `--device=cuda`. Keep `--dtype=float32` and `--compile=False` unless everything works and you want speed.
- Overrides use `--name=value`. A misspelled name is an error, so read the first 20 log lines to confirm the run started.
- `train.py` saves `out_greet/ckpt.pt` **only when validation loss improves**, so the file is always the best checkpoint.
- Resume an interrupted run with `--init_from=resume` (same other flags).

### Monitoring rules

Read the log every few minutes.

| Observation | Action |
|---|---|
| `val loss` falling, then flat for 3 evals in a row | Stop early. Training is done. |
| `val loss` rising while `train loss` falls | The model is memorising. Stop. Keep `ckpt.pt`. |
| `loss` is `nan` | Lower `--learning_rate` to `5e-4` and restart from scratch. |
| Out of memory | Lower `--batch_size` to 64 and raise `--gradient_accumulation_steps` to 2. |
| Very slow (over 2 seconds per iteration on CPU) | Reduce `--max_iters` to 1500, or move to a GPU runtime. |

Record the final train loss, best val loss, iteration of the best checkpoint, and wall-clock time.

---

## 7. Phase 4: Validator (build this before evaluating)

Create `scripts/validate.py`. The same rules must be re-implemented in `runtime/validator.js` and `runtime/Validator.kt`.

### Rules (a line passes only if all hold)

1. Length is between 6 and 70 characters after stripping.
2. No control tags (`<...>`) remain in the text.
3. Only allowed placeholders appear. Each placeholder appears at most once.
4. Placeholders are allowed by situation:

| Situation | Allowed placeholders |
|---|---|
| `timeOfDay`, `firstVisit`, `returning`, `streakBroken`, `goalReached`, `birthday`, `day_*`, `weather_*`, `holiday_*` | `{name}` (and `{appName}` for `firstVisit`) |
| `streak` | `{name}`, `{days}` |
| `resume` | `{name}`, `{resumeTitle}`, `{percent}` |
| `completed` | `{name}`, `{justCompleted}` |
| `milestone` | `{name}`, `{milestone}` |
| `count` | `{name}`, `{count}` |
| `briefing` | `{name}`, `{count}` |

5. Required placeholders: `streak` must contain `{days}`, `resume` must contain `{resumeTitle}`, `completed` must contain `{justCompleted}`, `milestone` must contain `{milestone}`, `count` must contain `{count}`.
6. No banned words (whole-word, case-insensitive): `stupid, idiot, hate, kill, dead, die, fat, lazy, loser`.
7. Braces are balanced, quotes are balanced, no `%`, `@`, `~`, no double spaces, no repeated word three times in a row.
8. Ends cleanly: the last character is a letter, digit, `.`, `!`, `?`, `)`, or `"`. Reject truncated text such as one ending in a comma or an open brace.
9. Safety by category: `finance` outputs must not contain humor markers (`lol`, `haha`, `😂`) and must not mention money jokes. Holiday lines (`holiday_*`) must not contain jokes. Reject if the tone is `humor` for those combinations at request time (the caller should never request them).
10. Not more than 2 exclamation marks.

### `scripts/validate.py` (create exactly this, extend if needed)

```python
import re

ALLOWED = {"name", "appName", "count", "days", "percent", "resumeTitle", "justCompleted", "milestone"}
PH = re.compile(r"\{(\w+)\}")
TAG = re.compile(r"<[^<>\s]+>")
BANNED = re.compile(r"\b(stupid|idiot|hate|kill|dead|die|fat|lazy|loser)\b", re.I)
JOKE = re.compile(r"(lol|haha|😂|🤣)", re.I)

SIT_ALLOWED = {
    "streak": {"name", "days"},
    "resume": {"name", "resumeTitle", "percent"},
    "completed": {"name", "justCompleted"},
    "milestone": {"name", "milestone"},
    "count": {"name", "count"},
    "briefing": {"name", "count"},
    "firstVisit": {"name", "appName"},
}
SIT_REQUIRED = {"streak": {"days"}, "resume": {"resumeTitle"}, "completed": {"justCompleted"},
                "milestone": {"milestone"}, "count": {"count"}}


def validate(text, sit="timeOfDay", app="generic"):
    """Return (ok, reason)."""
    t = text.strip()
    if not 6 <= len(t) <= 70:
        return False, "length"
    if TAG.search(t):
        return False, "control_tag_leak"
    if any(c in t for c in "%@~") or "  " in t:
        return False, "bad_chars"
    if t.count('"') % 2 or t.count("{") != t.count("}"):
        return False, "unbalanced"
    phs = PH.findall(t)
    allowed = SIT_ALLOWED.get(sit, {"name"})
    if any(p not in allowed for p in phs):
        return False, "bad_placeholder"
    if len(phs) != len(set(phs)):
        return False, "repeated_placeholder"
    if not SIT_REQUIRED.get(sit, set()).issubset(phs):
        return False, "missing_required_placeholder"
    if BANNED.search(t):
        return False, "banned_word"
    if not re.search(r"[A-Za-z0-9.!?)\"}]$", t):
        return False, "truncated"
    if re.search(r"\b(\w+)\s+\1\s+\1\b", t, re.I):
        return False, "repetition"
    if t.count("!") > 2:
        return False, "too_many_exclamations"
    if (app == "finance" or sit.startswith("holiday_")) and JOKE.search(t):
        return False, "unsafe_tone"
    return True, "ok"
```

### Runtime validators

Port the same rules to `runtime/validator.js` (`function validate(text, sit, app) -> {ok, reason}`) and `runtime/Validator.kt` (`fun validate(text: String, sit: String, app: String): Pair<Boolean, String>`). Add a small test file for each (at least 15 cases, including every failure reason). The runtime validator also fills placeholders afterward, and must reject the line if any placeholder has no value available.

---

## 8. Phase 5: Export and automated evaluation

### Export

```bash
mkdir -p ../greeting-model/model
python export.py ../greeting-model/model/model.bin --checkpoint out_greet/ckpt.pt
cp data/tok1024.bin ../greeting-model/model/tokenizer.bin
cp data/tok1024.model ../greeting-model/model/
ls -l ../greeting-model/model/model.bin     # expect about 1.2 MB
```

Optional int8 (try once, skip if it errors, and say so in the report):

```bash
python export.py ../greeting-model/model/model_q8.bin --version 2 --checkpoint out_greet/ckpt.pt
make runq
```

### Smoke test

```bash
./run ../greeting-model/model/model.bin -z ../greeting-model/model/tokenizer.bin \
  -t 0.7 -p 0.9 -n 64 -s 1 -i "<evening> <books> <timeOfDay> <humor> <in>"
```

Notes on the output format (check them on the first run, then adapt the parser):
- stdout contains the prompt tags followed by the generated text, so strip the five leading tags.
- Statistics such as tokens per second go to stderr.
- Generation ends on its own when BOS is produced. `-n 64` is the hard cap.

If the smoke test prints nothing or garbage, check in this order: `-z` points to the right tokenizer file, the tokenizer was built from the same `tok1024.model` used for training, `vocab_size` is 1024 in the checkpoint, the prompt uses exactly five tags in the dataset order.

### `scripts/eval_model.py` (create it)

Behaviour:
1. Load unique prefixes (the first five whitespace-separated tags) from `val.txt`, with their situation and app. Sample 500 prefixes (seeded).
2. For each prefix, call `run` with `-t 0.7 -p 0.9 -n 64 -s <seed>` through `subprocess`, with a 30 second timeout. Take the first line of stdout and strip the five leading tags with the regex `^\s*(<[A-Za-z_]+>\s*){5}`.
3. Run `validate(text, sit, app)` on each output.
4. Compute and write `reports/eval.json`:

| Metric | Definition | Target |
|---|---|---|
| `validator_pass_rate` | Share of outputs that pass | at least 0.90 |
| `best_of_3_pass_rate` | Share of prefixes where at least one of 3 seeds passes | at least 0.98 |
| `placeholder_correct_rate` | Passing outputs with correct required placeholders (for situations that need them) | at least 0.99 |
| `control_leak_rate` | Outputs containing a control tag | at most 0.01 |
| `novelty_rate` | Passing outputs that do not appear verbatim in `train.txt` | report only (higher means more variety, aim for at least 0.30) |
| `diversity` | Unique passing outputs divided by passing outputs, per prefix across 5 seeds | at least 0.30 |
| `unsafe_tone_count` | Humor outputs requested for finance or holidays (should be 0 by construction) plus any `unsafe_tone` failures | 0 |
| `region_in_marker_rate` | Region `in` outputs containing at least one Indian marker word (`chai, namaste, vanakkam, suprabhat, shubh, aaj, hai, ho, mausam, barish, garmi, thand, shabash, badhai, swagat, khabar, kaafi, ek, chalo, ji`) | report only, aim for at least 0.60 |
| `failures_by_reason` | Counts per validator reason | report |
| `tokens_per_second` | From run.c stderr | report |
| `latency_ms_p95` | Wall clock per generation | report, aim for under 300 ms on CPU |

5. Also save 40 random passing and 20 random failing examples in `eval.json` for the human reader.
6. Exit with a non-zero code if any target marked "at least" or "at most" fails, so the tuning loop can detect failure.

---

## 9. Phase 6: Tuning loop (only if evaluation fails)

Make **one change at a time**, retrain, re-evaluate, and log what happened in `REPORT.md`. Maximum three rounds before you stop and ask the user (section 3, rule 3).

| Symptom | Likely cause | Change to try |
|---|---|---|
| Many `truncated` or `repetition` failures | Under-trained, or sampling too wild | Lower temperature to 0.5 and top-p 0.85 in eval. If still bad, `--max_iters=6000` |
| Many `bad_placeholder` or `missing_required_placeholder` | Rare situations under-represented | Re-run `prepare_for_llama2c.py --oversample 6`, retrain |
| Many `control_leak` | Model not learning boundaries | Train longer, or lower `--dropout` to 0.05 |
| Outputs are exact copies of training lines (novelty under 10%) | Memorisation | Raise `--dropout` to 0.15, lower `--max_iters`, or add more varied lines to `seed_custom.jsonl`, then rebuild the dataset |
| Output ignores tone or region | Model too small for this many tags | Raise `--dim` to 96 (about 600K parameters, 2.4 MB) and `--n_heads` to 8, `--n_kv_heads` to 4 |
| Val loss plateaus high from the start | Learning rate too low or data too noisy | Try `--learning_rate=2e-3` once |
| Everything fails | Pipeline bug, not a tuning problem | Re-check section 5 facts and the tokenizer/vocab size match |

Larger models are allowed up to 5 MB as float32 (`--dim=128 --n_layers=6`, vocab 1024), but only after the 1 MB model has been evaluated and the failure is clearly capacity.

---

## 10. Phase 7: Generate greeting packs (recommended delivery mode)

The safest and cheapest way to use the model is to run it **at build time**, filter the output, and ship the result as ordinary template packs. This costs zero runtime memory and has no latency or crash risk.

Create `scripts/export_pack.py`:

1. Read the unique `(slot, app, sit, tone, region)` combinations from `dataset_all.jsonl`.
2. For each, generate 12 candidates with seeds 1 to 12 at temperature 0.7 and 0.9 (24 total).
3. Keep a candidate only if: it passes the validator, it is not already in the training data, it is not a duplicate within the same pool, and it has fewer than 45 characters (prefer short lines).
4. Write one JSON file per `(app, tone, region)` into `generated/packs/`, named `<app>.<tone>.<region>.json`, using the pack structure from the generic greeting spec:

```json
{
  "mode": "append",
  "timeOfDay": { "morning": ["..."], "afternoon": ["..."] },
  "streak": ["..."],
  "resume": ["..."],
  "weather": { "rain": ["..."], "hot": ["..."] },
  "holiday": { "diwali": ["..."] },
  "day": { "monday": ["..."] }
}
```

Mapping from situation names: `weather_rain` becomes `weather.rain`, `day_monday` becomes `day.monday`, `holiday_diwali` becomes `holiday.diwali`, `timeOfDay` with a slot becomes `timeOfDay.<slot>`, every other situation maps to the same name.

5. Print a summary: number of new lines per pack, and total.
6. Write the list of all generated lines to `generated/REVIEW.txt` for a human to skim. Mark every line in the `in` region with `[REVIEW LANGUAGE]` so a native Hindi or Tamil speaker can check it.

The app loads these packs through the template engine, so nothing in the runtime changes.

---

## 11. Phase 8: Runtime integration notes (document, and build only if asked)

Write `runtime/INTEGRATION.md` describing the following. Implement on-device inference **only if the user asked for it**. Batch packs (section 10) are the default.

### Flow at runtime

```
Context -> Rules pick (slot, app, situation, tone, region)
        -> [optional] model proposes up to 3 greetings (background, cached)
        -> validator filters
        -> first valid line is used
        -> any failure or timeout (over 250 ms) -> template pack line
```

Rules for the runtime:
- The greeting must never block the home screen. Generate in the background and use the cache or the template line.
- Never request `humor` for `finance`, or for any `holiday_*` situation.
- Use `<anytime>` as the slot for every non-time situation.
- Fill placeholders only after validation. If any placeholder has no value, discard the line.
- Do not repeat the last shown greeting.
- Keep a kill switch (remote config flag) to turn the model off without an app update.

### Option A: Android
- Compile `run.c` with the NDK as a shared library and call it through JNI (the C code is about 1,000 lines and has no dependencies), or port the inference loop to Kotlin.
- Ship `model.bin` and `tokenizer.bin` in `assets/` (about 1.3 MB total).
- Run on a background thread. Cache the last 10 outputs per prefix.

### Option B: Web
- Compile `run.c` to WebAssembly (Emscripten), or port the inference loop to JavaScript.
- Run inside a Web Worker. Cache results in memory.
- Expect to load about 1.3 MB of model and tokenizer files once.

### Option C: No on-device model
- Use only the generated packs from section 10. Recommended for most apps.

---

## 12. Quality and safety review

Before finishing, do all of these and write the results in `REPORT.md`:

1. Read the 60 saved examples in `eval.json` and judge them honestly: are they grammatical, on topic, and consistent with their tags?
2. Search all generated lines for: wrong greeting for the time slot (for example "Good morning" requested as `evening`), jokes in `finance` or `holiday_*`, text that sounds like real news, personal data patterns (emails, phone numbers, digits other than in placeholders), and offensive text.
3. List any systematic problem you saw, even if the metrics passed.
4. Flag every line in region `in` as "needs native speaker review". Do not claim the Hindi or Tamil is correct.
5. Confirm that the model never needs the user's real name: training data only contains the literal `{name}`.

---

## 13. `reports/REPORT.md` template

Fill every field from real measurements.

```markdown
# Greeting Model Report

## Environment
- OS / runtime:
- Python / torch versions:
- Device used (cpu/cuda):
- Disk issues and fixes:

## Data
- Lines (train/val):
- Vocab size, average tokens per line, longest line:

## Training
- Command used (exact):
- Parameters, file size (float32 / int8):
- Iterations run, wall-clock time:
- Final train loss / best val loss / best iteration:
- Rounds of tuning and what changed each time:

## Evaluation (from eval.json)
| Metric | Value | Target | Pass |
|---|---|---|---|

## Sample outputs
(10 good, 5 bad, with the prefix for each)

## Safety review findings
(section 12 results)

## Deliverables
(checklist from section 14)

## Known limitations
(honest list)

## Recommended next steps
```

---

## 14. Completion checklist

Mark each item only when you have verified it by running a command.

- [ ] `llama2.c` cloned, `run` compiled
- [ ] `data/tok1024.model`, `data/tok1024.bin`, `shard00.bin`, `shard01.bin` exist
- [ ] Longest tokenized line is 64 tokens or fewer
- [ ] Training ran, `reports/train.log` saved, best checkpoint exists
- [ ] `model/model.bin` exists and is about 1.2 MB
- [ ] Smoke test prints a plausible greeting that follows its tags
- [ ] `scripts/validate.py` exists, with unit tests for every failure reason
- [ ] `runtime/validator.js` and `runtime/Validator.kt` exist with tests
- [ ] `scripts/eval_model.py` ran, `reports/eval.json` saved, all targets pass (or the failure was reported after three tuning rounds)
- [ ] `scripts/export_pack.py` ran, packs written to `generated/packs/`, `generated/REVIEW.txt` written
- [ ] `runtime/INTEGRATION.md` written
- [ ] Safety review done, findings recorded
- [ ] `REPORT.md` complete, with no invented numbers
- [ ] `.gitignore` excludes `ckpt.pt`, `*.bin` shards, `.venv`, and `data/greetings_corpus.txt`

## 15. Final message to the user

When finished, reply with:
1. One sentence on whether the targets passed.
2. The 6 most important numbers (model size, best val loss, validator pass rate, best-of-3 pass rate, novelty rate, p95 latency).
3. The list of files delivered.
4. What needs a human (native-speaker review of `in` lines, a decision about on-device inference).
5. Any step you could not complete, and why.

Keep it short. Detail belongs in `REPORT.md`.
