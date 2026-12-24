# Document Translation Skills

**Translate the words. Keep the document.**

Open-source Agent Skills for translating PDFs and EPUBs into the language you choose — without turning your carefully formatted document into a wall of plain text.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PDF + EPUB](https://img.shields.io/badge/formats-PDF%20%2B%20EPUB-0f766e)](#choose-a-skill)
[![OpenAI skills](https://img.shields.io/badge/Agent%20Skills-ChatGPT%20%2B%20Codex-4b5563)](#quick-start)

[한국어 안내](README.ko.md) · [Test results](tests/RESULTS.md) · [Report a problem](https://github.com/sapsalian/document-translation-skills/issues)

## Why this exists

Most translation workflows extract text and lose the very things that make a document useful: where a figure appears, how a table is organized, which footnote belongs to which sentence, or how a reader navigates chapters.

These skills teach an AI agent to translate the content in context, preserve structure where possible, and verify the finished file — instead of simply returning a text translation.

| | Ordinary text extraction | Document Translation Skills |
|---|---|---|
| Output | Plain text | A new PDF or EPUB |
| Language | Often a predetermined target | Any requested target; asks if missing |
| Layout | Usually discarded | Format-aware reconstruction or structural reuse |
| Long documents | Easy to lose track | Explicit chunk ownership, checkpoints and merging |
| Verification | Usually manual | Structural and text checks plus visual review |

**Release status:** source and ZIP upload is pending. Download and source links below will become available after the first release upload.

## Choose a skill

| Skill | Best for | What it protects |
|---|---|---|
| [PDF Translation](skills/pdf-translate-preserving-format/SKILL.md) | Papers, manuals, reports, books, posters, scans | Page and reading structure, tables, equations, figures, links and searchable text where possible |
| [EPUB Translation](skills/translate-epub-preserving-format/SKILL.md) | E-books, illustrated books, documentation | XHTML, CSS, assets, chapter order, links, footnotes and navigation |

Both skills support explicit locale and script choices, such as Brazilian Portuguese, Traditional Chinese, Arabic, Hindi, Japanese and Korean. Script-specific rendering and fonts matter; language support is a workflow goal, not a promise that every document renders perfectly.

## Quick start

### ChatGPT

1. Download the ZIP for the skill you need:
   - [PDF skill ZIP](dist/pdf-translate-preserving-format.zip?raw=true)
   - [EPUB skill ZIP](dist/translate-epub-preserving-format.zip?raw=true)
2. Import it in ChatGPT's Skills interface, where skill upload is available.
3. Attach your document and ask for a translation.

Try these prompts:

> Translate this PDF into German. Preserve tables, equations, figures and the original layout where possible.

> Translate this EPUB into Spanish. Keep its chapters, styling, illustrations and navigation.

> Translate this document while preserving its formatting.

For the third prompt, the agent should ask which language you want **before** translating.

### Codex and other Agent Skills hosts

Install the desired skill directory (including its scripts and assets) in a host-supported skill location. Read the [OpenAI setup notes](platforms/openai/README.md) for packaging and dependencies. A [combined plugin ZIP](dist/document-translation-skills-openai.zip?raw=true) is available for testing in compatible OpenAI plugin workflows; it is not yet listed in the public plugin directory.

Claude-specific packaging is [planned](platforms/claude/README.md). The shared skill directories are designed to avoid duplicating the core workflow.

## How it works

1. **Agree on the target** — language, locale, script and scope. Never assume the target language.
2. **Inspect the source** — identify text, structure, images, equations, links and layout restrictions.
3. **Translate in context** — split long documents into accountable units; use parallel workers when supported, a shared glossary, and checkpoints.
4. **Rebuild carefully** — choose format-specific rendering or reuse original EPUB markup and resources.
5. **Verify before delivery** — check completeness, text extraction, language, resources, links and representative or full-page renders. Report anything that cannot be retained.

The model translates. Bundled Python scripts assist with extraction, work planning, assembly and validation. These are **Agent Skills**, not a standalone translation API or a machine-translation engine. No separate translation API key is required by the scripts.

## Tested on real documents

The first forward tests downloaded files from public sources and checked the actual generated files.

| Source | Translation | Result |
|---|---|---|
| CDC handwashing poster (PDF) | English → Japanese | 18/18 source text IDs accounted for; original page size and all 311 vector paths retained using a document-specific region overlay |
| W3C dummy PDF | English → German | Searchable German text, 16/16 Unicode coverage |
| W3C dummy PDF | English → Arabic | Searchable Arabic text, 12/12 Unicode coverage with the optional WeasyPrint backend |
| *The Tale of Peter Rabbit* (EPUB) | English → Spanish | 36/36 story paragraphs translated, all 29 images and 3 CSS files unchanged; 41 pages opened/rendered in MuPDF |

See [the complete test notes](tests/RESULTS.md), including limitations and regression checks. The source books and translated documents are not bundled.

## What to expect

**PDF:** PDF is a final-page format, not an editable layout source. Longer translations, complex forms, scanned documents, accessibility tags, exact typography or vector artwork may require a specialized strategy. Identical line breaks, pagination and form behavior are not guaranteed.

**EPUB:** Reusing the original archive structure preserves the reading experience more faithfully than converting from plain text. The dimensions and pagination of reflowable books still depend on your reader, font size and target language. DRM-protected content is not supported.

**Quality:** Automated checks help catch structural defects and missing content. They do not prove semantic accuracy. Review important translations yourself, particularly medical, legal, safety and financial documents.

## Build and contribute

```bash
git clone https://github.com/sapsalian/document-translation-skills.git
cd document-translation-skills
python3 scripts/package.py
```

The package script builds both individual skill ZIPs and an OpenAI plugin ZIP. EPUB checks use Python's standard library; PDF workflows may require PDF tools, fonts, browser rendering and other optional dependencies described in the skill.

```text
skills/              Shared, format-specific workflows and helpers
platforms/openai/    OpenAI packaging and installation notes
platforms/claude/    Reserved for future Claude integration
tests/               Real-document test results
scripts/             Reproducible packaging
dist/                Downloadable ZIP files
```

Contributions are welcome: new language tests, layout edge cases, reproducible bug reports, accessibility preservation and platform adapters. Please use public-domain, openly licensed or otherwise authorized sample documents and avoid uploading private files.

## License and privacy

[MIT](LICENSE) for original project code and instructions. Bundled KaTeX retains its [own MIT notice](skills/pdf-translate-preserving-format/assets/katex/LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) and [privacy notes](PRIVACY.md).

If you find this project useful, consider starring the repository or sharing a test case. Every well-documented edge case makes document translation better for the next reader.
