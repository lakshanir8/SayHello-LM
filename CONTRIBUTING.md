# Contributing

Thanks for helping. This project is small, so keep changes small too.

## Setup
Python 3.10+ and Node 22 run the validators and tests. Training needs `pip install -r requirements.txt`. Kotlin 2.0 and JDK 11+ are only needed for the Kotlin port.

## Before you open a pull request
Run the checks listed in the PR template. CI runs the same ones.

## Rules that matter
- The grammar is data: change `grammar/tags.json` or the grammar rules, then run `scripts/build_grammar.py` and `scripts/gen_tag_docs.py`. Do not hand-edit generated tables or `tests/vectors.json`.
- The Python, Node and Kotlin validators must agree on every vector. Change all three together.
- No digits in generated lines. No humor in finance, health, meditation, ride, holidays or severe weather. No medical, diet or weight advice.
- Tamil, Hindi and `in` lines and festival wording stay `pending` until a native speaker approves them in `review/REVIEW_new_tags.csv`.
- No API keys in code, tests or clients. Weather tests never call the network.
- Report only measured results. If you could not verify something, say so.

## Model changes
New models go in `model/experiments/` first. `model/model.bin` changes only when every target in `MODEL_CARD.md` passes and no old situation regresses.
