# Claude

The skill folders in `skills/` are used as they are; there is no Claude-specific fork.

- **Claude apps (web, desktop):** upload `dist/pdf-translate.skill` and `dist/epub-translate.skill` where the app manages skills. A `.skill` file is the same ZIP as `dist/*.zip`. Code execution must be enabled.
- **Claude Code:** copy `skills/pdf-translate` and `skills/epub-translate` into `~/.claude/skills/` or a project's `.claude/skills/`.

The skills ask for the target language with a multiple-choice question when the host offers one, and deliver the finished file to the conversation. They were developed and tested in Claude's sandbox (Python 3, Chromium via Playwright, Noto CJK fonts).
