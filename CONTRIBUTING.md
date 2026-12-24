# Contributing

## Reporting a problem

Open an issue with: the skill (`pdf-translate` / `epub-translate`), host (Claude, ChatGPT, Codex …), source and target language, what you expected and what happened, and — if you can share it — a small sample file that reproduces it. Use public-domain, openly licensed or your own documents only.

## Changing code

1. `python3 tests/run_tests.py` and `python3 tests/test_safety.py` must pass before and after your change.
2. `skills/pdf-translate/scripts/lang.py` and `skills/epub-translate/scripts/lang.py` are the same file (each skill must install on its own). Change both; the tests check they match.
3. Add a test case for new behaviour: a folder in `tests/cases/` named `pdf-…` or `epub-…-LANG` with the translator's files (`content.txt` + `layout.json`, or `tr/` + `terms.txt` + `labels.json`).
4. Keep SKILL.md short and explain *why* a rule exists; agents follow reasons better than commands.
5. `python3 scripts/package.py` rebuilds `dist/`.

## Good first contributions

- English versions of the script messages (currently Korean).
- Test cases for more languages and scripts (Hindi, Thai, Hebrew, Traditional Chinese …).
- Layout cases the PDF typesetter can't handle yet (three columns, posters, forms).
