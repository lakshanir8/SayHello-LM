# Weather fixtures

Source: **hand-built from each provider's documented response shape. They are NOT recordings of live calls.**
No live call was made while building this module (no key, and the task forbids live calls in tests).
Field names and condition codes follow the pages recorded in `docs/WEATHER.md`.
Real responses carry more fields. The mapping reads only the fields listed there.
Regenerate with `node scripts/gen_weather_fixtures.mjs`. Expected tags are in `weather/tests/expected.json`.
Before release, record at least one real response per provider and compare. This is listed as unverified in the report.
