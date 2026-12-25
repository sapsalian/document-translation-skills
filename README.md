# Document Translation Skills

**Translate the words. Keep the document.**

Agent Skills that translate a whole PDF or EPUB into the language you choose and hand back a new PDF or EPUB — with its pages, columns, tables, figures, equations, links, footnotes and navigation still in place.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Formats](https://img.shields.io/badge/formats-PDF%20%2B%20EPUB-0f766e)](#the-two-skills)
[![Hosts](https://img.shields.io/badge/Agent%20Skills-Claude%20%2B%20ChatGPT%20%2B%20Codex-4b5563)](#install)

[한국어](README.ko.md) · [Test results](tests/RESULTS.md) · [Report a problem](https://github.com/sapsalian/document-translation-skills/issues)

![A chart in a PDF before and after translation: the axis and legend labels are now Korean](docs/figure-labels.png)

```bash
npx skills add sapsalian/document-translation-skills
```

No terminal? See [Install](#install) for the Claude and ChatGPT apps.

![Original and translated pages side by side](docs/comparison.gif)

[PDF comparison](docs/pdf-comparison.png) · [EPUB comparison](docs/epub-comparison.png)

## Why

Most translation tools pull the text out and give you back a wall of text. The figure is no longer next to the paragraph that explains it, the table is a list of numbers, the footnote has lost its sentence, and the e-book has no chapters.

These skills let an AI agent translate in context *and* rebuild the document, then verify the result before handing it over.

| | Usual text translation | These skills |
|---|---|---|
| Output | Plain text | A new PDF or EPUB |
| Target language | Often fixed | Any language you name; asks if you didn't |
| Layout | Lost | PDF re-typeset on the original page grid; EPUB markup and resources reused |
| Long documents | Easy to lose track | Chunks with owned paragraph IDs, shared glossary, merge checks |
| Verification | Manual | Missing paragraphs, numbers, citations, glossary, leftover source text, structure audit, epubcheck, visual review |

## The two skills

| Skill | For | Keeps |
|---|---|---|
| [`pdf-translate`](skills/pdf-translate/SKILL.md) | Papers, reports, manuals, general documents, scans | Page size, columns, sidebars, headers/footers, tables (rebuilt as tables), figures (only their text replaced), LaTeX equations, links and citations, searchable text |
| [`epub-translate`](skills/epub-translate/SKILL.md) | E-books and documentation | Every XHTML tag and attribute, CSS, fonts, images (text inside them replaced), links, footnotes, tables, spine, NCX and nav |

Both support any target language. Per-language settings (fonts, size, line spacing, line breaking, writing direction) live in `lang.py`. Right-to-left languages get right-to-left pages and books while equations, code, SVG and links stay left-to-right.

## Install

**Any agent, from a terminal:** `npx skills add sapsalian/document-translation-skills` installs both skills for the agent you pick.

**Claude (claude.ai, desktop):** download from [`dist/`](dist) (or the latest release) and upload `pdf-translate.skill` / `epub-translate.skill` where your Claude app manages skills. Code execution must be enabled.

**Claude Code, as a plugin** (2.1.275 or later):

```text
/plugin install document-translation-skills --marketplace sapsalian/document-translation-skills
```

Or copy `skills/pdf-translate` and `skills/epub-translate` to `~/.claude/skills/` (all projects) or `.claude/skills/` (one project).

**ChatGPT:** import `pdf-translate.zip` / `epub-translate.zip` from [`dist/`](dist) in the Skills interface where available.

**Codex and other Agent Skills hosts:** put the skill folders, with `scripts/` and `assets/`, in a skill location your host supports. See [platforms/](platforms).

Then attach a document and ask:

> Translate this PDF into German.

> 이 EPUB 한국어로 번역해줘.

> Translate this document and keep its formatting. ← the agent asks which language first

### Requirements

The scripts run in the agent's sandbox. They need Python 3.10+ and:

- PDF: `pdfplumber`, `Pillow`, `playwright` with Chromium, Poppler (`pdftoppm`), fonts for the target language (e.g. Noto CJK, Noto Sans Arabic). Optional: `pymupdf` + `matplotlib` for the fallback typesetter.
- EPUB: `lxml`, `Pillow`, fonts for text drawn into images. Optional: Java + epubcheck, `tesseract` to locate text in images.

`python3 scripts/preflight.py --lang LANG` inside a skill folder reports what is missing without installing anything. Chromium runs with its sandbox on; where the environment cannot provide one (often when running as root in a container), the PDF skill uses the fallback typesetter unless you allow `--allow-unsandboxed`.

No translation API or account is used. The model you are talking to does the translating.

## How it works

1. **Settle the target language** — from your request, or by asking. Never guessed.
2. **Inspect** — every page or document, paragraph IDs, columns, figures, links, images; a glossary of recurring terms.
3. **Translate** — paragraph by paragraph (PDF) or unit by unit with tag placeholders (EPUB); long documents in chunks with a shared glossary.
4. **Rebuild** — PDF: HTML on the original page grid, typeset by Chromium with KaTeX math; EPUB: translated text put back into the original markup.
5. **Verify** — automatic checks, then the agent renders and looks at the pages.

The model translates; the bundled scripts extract, typeset, assemble and check.

## Tested

`python3 tests/run_tests.py` rebuilds every case from the fixtures and requires zero errors.

| Case | Source → target | Result |
|---|---|---|
| JOSS paper, 4 pages, figure with labels | English → Korean | 0 errors |
| JOSS paper, page 1 | English → Japanese | 0 errors |
| JOSS paper, page 1 | English → Arabic (RTL) | 0 errors |
| Sample book with cover, diagram, footnote, table, nav | English → Korean / Spanish / Arabic (RTL) | 0 errors, structure audit and epubcheck pass |

Beyond the bundled cases, the skills were used on longer papers (22-page DeepSeek-R1, equation-heavy Normalizing Flows) and round-trip tested on three real EPUBs (Moby-Dick, Children's Literature, Accessible EPUB 3). Details and limits: [tests/RESULTS.md](tests/RESULTS.md).

## Limits

- **PDF is a final-page format.** The skill re-typesets text on the original grid; it does not edit the PDF in place. Line breaks and sometimes page breaks differ, three-column or poster-like layouts need manual region work, form fields and accessibility tags are not carried over.
- **EPUB pagination** depends on the reader and font size. DRM-protected books are refused.
- **Checks catch structure, not meaning.** They find missing paragraphs, changed numbers and untranslated text, not mistranslations. Review important medical, legal, safety and financial translations yourself.
- Script messages are currently in Korean; the skill instructions tell the agent what they mean.

## Repository layout

```text
.claude-plugin/           Claude plugin and marketplace manifests, icon
skills/pdf-translate/     SKILL.md, references/, scripts/, assets/katex/, agents/openai.yaml
skills/epub-translate/    SKILL.md, references/, scripts/, agents/openai.yaml
platforms/                notes for Claude and OpenAI hosts, OpenAI plugin manifest
tests/                    fixtures, translated cases, run_tests.py, RESULTS.md
docs/                     comparison images
scripts/package.py        builds dist/ (skill ZIPs, .skill copies, OpenAI plugin ZIP, SHA256SUMS)
```

## Contributing

Bug reports with a small, shareable sample are the most useful thing. New language tests, layout edge cases and translations of the script messages are welcome. Please only use public-domain, openly licensed or your own documents. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) for the project's code and instructions. KaTeX keeps its [MIT license](skills/pdf-translate/assets/katex/LICENSE); test fixtures keep theirs — see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Privacy: [PRIVACY.md](PRIVACY.md).
