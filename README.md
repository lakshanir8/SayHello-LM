<p align="center"><img src="assets/banner.svg" alt="SayHello-LM" width="100%"></p>

**SayHello-LM** is a tiny generative language model (not an LLM) that writes one-line app greetings. A prompt of five control tags goes in, one short line comes out, a validator checks it, and a template line is the fallback. The model has 292,800 parameters, is 1.17 MB as float32 (332 KB as int8), and runs with Andrej Karpathy's llama2.c. This is version v3, English only.

> **Status in one line:** on the validator, v3 passes 99.9 to 100% of raw lines per time slot (float32, 1,000 lines per slot, one try). Passing the validator does not mean a line is good writing. Phone speed is not measured. See [Limits](#limits).

## Base files

The project started from the original dataset, the original task guide, and
prepare_for_llama2c.py. They are kept unchanged in data/original/,
docs/original-guide/ and scripts/original/. MODEL_CARD.md lists where this
version differs from the guide.

## Contents
[How it works](#how-it-works) · [How it phrases](#how-it-phrases) · [Architecture](#architecture) · [Training](#training) · [Results](#results) · [Dataset](#dataset) · [Libraries and tools](#libraries-and-tools) · [Run it](#run-it) · [Limits](#limits) · [Repo layout](#repo-layout) · [Licence](#licence)

## How it works
<p align="center"><img src="assets/workflow.svg" alt="Animated workflow: app rules, control tags, model, validator, output or template fallback" width="100%"></p>

1. **App rules** choose the situation. The model never decides that. The app knows the time of day, whether it is a first visit, a streak, a birthday, and so on.
2. **Control tags** become the prompt: `<slot> <app> <situation> <tone> <region>`. There is no free text in the prompt.
3. **The model** continues the prompt with one line. Generation stops when the model emits the BOS token or after 64 tokens.
4. **The validator** ([`scripts/validate2.py`](scripts/validate2.py)) rejects bad lines: wrong length, leaked tags, disallowed or repeated placeholders, banned words, digits and am/pm, wrong time-of-day words for the slot, truncated text, too many exclamation marks.
5. **Output or fallback.** A passing line is shown with `{name}` and other placeholders filled by the app. A failing line is dropped and the app uses a template line. This fallback is part of the guide's design; it is not in this repo.

The animation above shows two real cases. Case 1 is a v3 float32 line that passes. Case 2 is a line from the v3 int8 group-32 model that the validator rejected (`bad_placeholder`, see `reports/q8g32_raw.json`). A GIF copy is in [`assets/workflow.gif`](assets/workflow.gif).

## How it phrases
Prompt format and allowed values:

| Tag | Values |
| --- | --- |
| slot | `morning`, `afternoon`, `evening`, `night`, `lateNight`, `anytime` |
| app | `generic`, `productivity`, `music`, `fitness`, `books`, `games`, `finance`, `food`, `shopping`, `travel`, `news`, `learning` |
| situation | `timeOfDay`, `firstVisit`, `returning`, `streak`, `streakBroken`, `resume`, `completed`, `milestone`, `goalReached`, `count`, `birthday`, `briefing`, `day_*`, `weather_*`, `holiday_*` |
| tone | `plain`, `humor` |
| region | `gen` (v2 and v3 data); `in` exists only in the original dataset |

Placeholders the model may write: `{name}`, `{appName}`, `{count}`, `{days}`, `{percent}`, `{resumeTitle}`, `{justCompleted}`, `{milestone}`. Which ones are allowed depends on the situation. The app fills them. The model never sees real names.

The time-of-day lines in the v2/v3 data are built from an opener plus a short tail, and each slot has its own openers. Most frequent openers per slot in `data/` (660 lines each unless noted):

| Slot | Openers |
| --- | --- |
| morning | Good morning, Rise and shine, Hello this morning, Fresh morning, Morning |
| afternoon | Hi this afternoon, Fresh afternoon, Good afternoon, Afternoon |
| evening | Good evening, Evening, Welcome back this evening, Hello this evening |
| night | Hello tonight, Quiet night, Late evening, Hi tonight |
| lateNight | Still up, Night owl, Midnight hours, Late night, Burning the midnight oil |

Real lines. "Model" rows were generated with the v3 float32 model (`run`, temperature 0.7, top-p 0.9, `-n 64`) and checked with `validate2.py`. "Dataset" rows are copied from the data files.

| Prompt | Line | Source | Validator |
| --- | --- | --- | --- |
| `<morning> <fitness> <timeOfDay> <plain> <gen>` | Fresh morning, {name}. Fresh start ahead | Model, seed 3 (also a training line) | ok |
| `<morning> <fitness> <timeOfDay> <plain> <gen>` | Good morning, {name}. Let's keep moving | Model, seed 2 (not in the data) | ok |
| `<morning> <fitness> <timeOfDay> <plain> <gen>` | Rise and shine, {name}. Time to unwind | Model, seed 45 (not in the data) | ok, but the wording does not fit a morning |
| `<evening> <books> <timeOfDay> <humor> <gen>` | Good evening, {name}! Day survived, nice work | Model, seed 3 (also a training line) | ok |
| `<evening> <books> <timeOfDay> <humor> <gen>` | Good evening, {name}. The couch says hello | Model, seed 9 (not in the data) | ok |
| `<anytime> <learning> <streak> <plain> <gen>` | Streak alive, {name}. {days} days and counting | Model, seed 3 (also a training line) | ok |
| `<anytime> <news> <briefing> <plain> <gen>` | Hello, {name}. Your briefing has {count} items | Model, seed 3 (also a training line) | ok |
| `<morning> <music> <timeOfDay> <plain> <gen>` | Late night, {name}. Your pillow is waiting | v2 float32 output, `reports/v2-history/eval_f32.json` | rejected, `wrong_slot` |
| `<night> ...` | Hello, {name}! Glad you found {appName} | v3 int8 g32 output, `reports/q8g32_raw.json` | rejected, `bad_placeholder` |
| `<night> <food> <timeOfDay> <humor> <gen>` | Hello tonight, {name}. Recipe roulette is open | Dataset (`data/train.txt`) | n/a |
| `<anytime> <travel> <birthday> <plain> <gen>` | Many happy returns, {name}. Enjoy your special day | Dataset (`data/train.txt`) | n/a |
| `<evening> <books> <timeOfDay> <humor> <in>` | Good evening, {name}. Chai and one more chapter? | Original dataset (`data/original/README.md`) | n/a |
| `<anytime> <music> <weather_humid> <plain> <in>` | Umas bhari garmi, {name}. Paani piyo. Rainy day playlist? | Original dataset (`data/original/train.txt`) | n/a |

The third row shows what the validator can and cannot do: it checks form and time-of-day words, not whether the sentence makes sense.

## Architecture
<p align="center"><img src="assets/architecture.svg" alt="Model architecture" width="100%"></p>

The sizes come from the llama2.c header of `model/model.bin`: dim 64, hidden 172, 5 layers, 8 heads, 4 KV heads, vocab 1024, max sequence 64. The tokenizer is a 1,024-token SentencePiece BPE model ([`model/tok1024.model`](model/tok1024.model)).

## Training
<p align="center"><img src="assets/loss_curve.png" alt="Training and validation loss for v3" width="80%"></p>

v3 continues the v2 checkpoint (800 steps) to 2,800 steps in total on CPU. Validation loss went from 0.5731 to 0.4593. The loss log for steps 0 to 800 is not in this repo; `reports/v2-history/train_last_chunk.log` holds only the tail of that run. Training command: [`scripts/run_train.sh`](scripts/run_train.sh).

## Results
Method: 1,000 lines per time slot, 12 apps, plain and humor, temperature 0.7, top-p 0.9, one try per line, no retry filter, `timeOfDay` situation only. Same validator (`validate2.py`) for v2 and v3.

<p align="center"><img src="assets/pass_rate.png" alt="Pass rate by slot for v2 and v3 exports" width="85%"></p>

| Model | Size | Raw pass, morning / afternoon / evening / night / lateNight (%) | With forced opener (%) |
| --- | --- | --- | --- |
| v2 float32 | 1.17 MB | 64.5 / 67.1 / 67.7 / 66.0 / 66.3 | not measured |
| v3 float32 | 1.17 MB | 99.9 / 100 / 100 / 100 / 100 | 100 / 100 / 100 / 100 / 100 |
| v3 int8, group 32 (`model_q8.bin`) | 332 KB | 100 / 100 / 99.7 / 99.8 / 99.9 | 99.8 / 99.8 / 100 / 99.6 / 100 |
| v3 int8, group 64 (`model_q8_gs64.bin`) | 313 KB | 97.0 / 81.6 / 94.9 / 83.9 / 95.9 | 97.1 / 85.7 / 95.8 / 86.6 / 97.3 |

"Forced opener" fixes the first words in the prompt from a list of openers that belong to one slot. The int8 group-64 export loses quality, mostly through bad placeholders, so `model_q8.bin` is the group-32 export.

<p align="center"><img src="assets/novelty.png" alt="Novelty of v3 lines against the train file and against train, val and test" width="85%"></p>

Novelty against the train file only is about 28 to 40% for v3 float32 and int8 group 32, but the dataset also holds val and test lines from the same grammar. Counted against train, val and test together, only about 5% of passing lines (5,000 greetings, temp 0.7, top-p 0.9, float32) are new; at temp 1.0, top-p 0.95 about 9%. Unique lines per 1,000: 400 to 500 raw. The grammar is small, so new lines are mostly recombinations of training phrases.

## Dataset
Two datasets are in the repo.

| | Original (`data/original/`) | v2 and v3 (`data/`) |
| --- | --- | --- |
| How made | `build_dataset.py` from hand-written seed lists plus `seed_custom.jsonl` | `scripts/gen_corpus.py` from a slot-aware grammar, filtered by `validate2.py` |
| Lines | 25,805 (train 25,031, val 774) | 34,634 (train 22,850, val 2,730, unseen combinations 9,054) |
| Unique sentences | 9,092 | 10,508 |
| Region | gen 13,772, in 12,033 | gen only |
| Tone | plain 14,849, humor 10,956 | plain 21,720, humor 12,914 |
| Lines with digits | 121 | 0 |
| Languages | English, plus Hindi and Tamil words in Roman script | English |

<p align="center"><img src="assets/dataset_situations.png" alt="Lines by situation, original vs v2/v3" width="95%"></p>
<p align="center"><img src="assets/dataset_region_tone.png" alt="Region and tone split" width="85%"></p>

Line format: `<slot> <app> <situation> <tone> <region> text`. Safety rules in the data: no humor lines for `finance` (0 in v2/v3 `train.txt`), holiday lines are plain only, no real news content, no real names. The original README says its Hindi and Tamil words need a native speaker's review; no review is recorded. Only 693 sentences appear in both datasets. More detail: [MODEL_CARD.md](MODEL_CARD.md).

## Libraries and tools
| Tool | Version / source | Used for |
| --- | --- | --- |
| llama2.c (Karpathy) | commit 350e04f, 2024-05-29, built here with gcc to produce the examples above | `run` / `runq` inference, `train.py`, `export.py` |
| SentencePiece | imported by `scripts/prepare_for_llama2c.py`; version not recorded | tokenizer training |
| PyTorch | `model/ckpt.pt` is a PyTorch checkpoint; version not recorded | training |
| Python 3.10.12, matplotlib 3.10.9, NumPy 2.2.6, Pillow 12.3.0 | verified in the environment that made the charts | charts in this README |
| Google Chrome 157.0.8103.78 (headless) and FFmpeg 8.1.3 | verified | rendering `workflow.svg` frames and `workflow.gif` |

## Run it
Clone and build llama2.c, then:

    ./run model/model.bin -z model/tok1024.bin -t 0.7 -p 0.9 -n 64 -i "<evening> <books> <timeOfDay> <humor> <gen>"
    ./runq model/model_q8.bin -z model/tok1024.bin -t 0.7 -p 0.9 -n 64 -i "<evening> <books> <timeOfDay> <humor> <gen>"

The output starts with the five prompt tags, then the line. Strip the tags, then run the line through `scripts/validate2.py`:

    from validate2 import validate
    ok, reason = validate("Good evening, {name}! Day survived, nice work", "timeOfDay", "books", "evening")

Regenerate the v2/v3 data with `scripts/gen_corpus.py`; prepare tokenizer and shards with `scripts/prepare_for_llama2c.py --vocab_size 1024`. `scripts/eval4.py` and `scripts/run_train.sh` point at `/tmp` paths from the build machine; edit them first.

## Limits
- Passing the validator checks form and time-of-day words, not meaning or quality. Example: "Rise and shine, {name}. Time to unwind" passes for a morning prompt.
- English only. Hindi and Tamil were dropped in v2 and v3.
- Not measured: speed on a phone, the int8 group-32 file in an Android runner (check that the runner reads the group size from the file header), situations other than `timeOfDay` at scale.
- The Kotlin and JS validators from the original guide were not updated to the v2 rules, and are not in this repo.
- Nothing here is deployed.

## Repo layout
`model/` weights and tokenizer · `data/` v2/v3 data · `data/original/` original dataset · `scripts/` generator, validator, training, export, eval · `scripts/original/` original prepare script · `reports/` raw eval JSON and logs · `docs/original-guide/` original task guide · `assets/` images used above · [MODEL_CARD.md](MODEL_CARD.md) · [THIRD_PARTY.md](THIRD_PARTY.md)

## Licence
MIT, see [LICENSE](LICENSE). Copyright 2026 Lakshan I R. Built on llama2.c by Andrej Karpathy (MIT); see [THIRD_PARTY.md](THIRD_PARTY.md).
