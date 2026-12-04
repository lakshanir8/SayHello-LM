## What changed

## Checks (run locally, paste results if they fail)
- [ ] `python3 scripts/build_grammar.py --check`
- [ ] `python3 scripts/gen_tag_docs.py --check`
- [ ] `python3 scripts/make_vectors.py --check`
- [ ] `python3 tests/test_vectors.py` and `node tests/test_vectors.mjs`
- [ ] `python3 tests/test_weather_mapping.py` and `node tests/test_weather.mjs`
- [ ] Legacy data still regenerates byte-identically (`gen_corpus.py --legacy`)

## Notes
- [ ] No API keys, personal data or live weather calls in tests
- [ ] Tamil, Hindi and `in` lines I added are marked `pending` (not approved)
- [ ] Model files changed? If yes, say which and why
