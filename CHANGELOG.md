# Changelog

## Unreleased (branch tags-weather): tags_version 2
- Added `grammar/tags.json` registry, data-driven `grammar/grammar.json`, `scripts/validate3.py` with new reason codes, JS and Kotlin ports, 1,279 shared test vectors (parity 0 mismatches in Python, Node, Kotlin).
- Added new situations, days, weather values, holidays, apps, tones and regions; data `data/v5`. Regional lines are pending review.
- README tag tables are generated (`scripts/gen_tag_docs.py`, checked in CI).
- Added the weather module (`weather/`, `docs/WEATHER.md`) with tests and fixtures.
- Trained v5 model. It did not pass the strict targets and is published only in `model/experiments/v5/`. Default model unchanged.
- Legacy `weather_storm` lines with humor, "!" or "stay indoors" are dropped from v5 data because they break the severe-weather rules.
