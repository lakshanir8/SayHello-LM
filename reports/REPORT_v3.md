# Greeting model v3 (English only)
Same architecture and data as v2 (dim 64, 5 layers, vocab 1024). Trained longer: 2,800 iters total (v2: 800), val loss 0.573 -> 0.459. Validator is v2 (validate2.py), unchanged.

Method: 1,000 lines per slot, 12 apps, plain+humor, temp 0.7, top-p 0.9, one try per line, NO retry filter. "raw" = model picks the opener. "force" = the opener is fixed in the prompt from a slot-only list (openers seen 100+ times in training data that belong to exactly one slot, e.g. Good morning, Rise and shine, Hello tonight, Late evening, Burning the midnight oil), and the model writes the rest.

| model | raw pass (morning/afternoon/evening/night/lateNight) | forced-opener pass |
| float32 (1.17 MB) | 99.9 / 100 / 100 / 100 / 100 | 100 / 100 / 100 / 100 / 100 |
| int8 group 32 (332 KB, model_q8.bin) | 100 / 100 / 99.7 / 99.8 / 99.9 | 99.8 / 99.8 / 100 / 99.6 / 100 |
| int8 group 64 (313 KB, model_q8_gs64.bin) | 97.0 / 81.6 / 94.9 / 83.9 / 95.9 | 97.1 / 85.7 / 95.8 / 86.6 / 97.3 |

Int8 with group size 64 loses quality (mostly bad {placeholder} output), so model_q8.bin is the group-32 export. Check that the phone runtime reads the group size from the file header (llama2.c does).
Novelty vs the train file: about 28-40% (raw, float32/int8 g32). Correction: against train+val+test together it is about 5% (float32, 5,000 lines, temp 0.7). Unique lines per 1,000: 400-500 raw, 320-430 forced (forced openers cut variety, the grammar is small).
Not verified: phone speed, Kotlin/validator.js not updated to v2 rules, group-32 int8 in the Android runner, non-timeOfDay situations, Hindi/Tamil (dropped). Nothing deployed.
