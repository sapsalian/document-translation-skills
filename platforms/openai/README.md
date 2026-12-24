# OpenAI (ChatGPT, Codex)

The same skill folders are used; `agents/openai.yaml` and `assets/icon.svg` inside each skill hold the OpenAI display metadata and are ignored by other hosts.

- **ChatGPT:** import `dist/pdf-translate.zip` / `dist/epub-translate.zip` in the Skills interface where skill upload is available.
- **Codex:** install the skill folders, including `scripts/` and `assets/`, in a supported skill location.
- **Plugin:** `python3 scripts/package.py` also builds `dist/document-translation-skills-openai.zip` from `plugin.json` and both skills. It is a submission candidate, not a listed plugin; follow OpenAI's current packaging and submission documentation and test it in your own workspace first.
