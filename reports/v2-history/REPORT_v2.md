# Greeting model v2 (English only)
Training data is rebuilt: the original dataset was not in the zip, so a slot-aware grammar corpus (scripts/gen_corpus.py) was generated, filtered with the new validator (scripts/validate2.py), then split 65/9/26 by hash (train 22,850 / val 2,730 / unseen-combos 9,054). Same architecture (dim 64, 5 layers, vocab 1024), 800 iters CPU, val loss 0.573 (plateau). Region tag: gen only.

## Validator v2 adds
Reject digits and am/pm, wrong time-of-day words per slot, wrong weekday, justCompleted etc. kept as before. 5 slots + anytime. Not ported to validator.js / Validator.kt (still v1).

## Measured: 1,000 generations per slot (timeOfDay, 12 apps, plain+humor), temp 0.7, top-p 0.9
Failures are all wrong_slot (model often ignores the slot tag: e.g. "Good morning" under afternoon). No digit, format, placeholder failures.
| slot | float32 pass@1 | int8 pass@1 | unfixed after up to 5 tries (f32 / int8) | novel vs train (f32 / int8) |
| morning | 64.5% | 67.7% | 11 / 8 | 30% / 48% |
| afternoon | 67.1% | 67.9% | 5 / 3 | 33% / 47% |
| evening | 67.7% | 76.7% | 4 / 2 | 34% / 48% |
| night | 66.0% | 69.3% | 3 / 3 | 29% / 46% |
| lateNight | 66.3% | 70.7% | 1 / 5 | 31% / 48% |
Before (old model, report): 99.2% pass on the old, weaker validator over 364 prefixes, 13% novel; on the new validator it would have scored lower (5 wrong-slot, 18 digit lines found by hand).
## Honest status
Raw output is NOT 100% valid: about 1 in 3 lines has a wrong-slot greeting. With the validator as a mandatory filter and up to 5 retries, 98.9-99.9% of prompts get a valid line; the rest fall back to template packs. Zero wrong-slot/digit lines are shown only because the filter rejects them. Cause: model too small / undertrained to condition on the slot tag. Next steps: train longer or bigger (dim 96), or constrain the opener token by slot.
## Not verified
Real phone speed, Kotlin and JS validators (not updated for v2), Hindi/Tamil (dropped), non-timeOfDay situations (not evaluated at 1,000 samples), int8 sampling used runq on desktop CPU. Novelty is measured against training lines only; the grammar is small so unseen lines are recombinations.
