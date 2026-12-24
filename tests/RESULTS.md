# Test results

## Bundled regression cases

`python3 tests/run_tests.py` rebuilds each case from `tests/fixtures/` with the skill scripts and fails on any `[오류]` (error). Results on 2026-12-25 (Linux, Python 3, Chromium via Playwright, Noto CJK fonts, DejaVu as the Arabic fallback font, epubcheck 5.1.0):

| Case | Source → target | Errors | Review items | Notes |
|---|---|---|---|---|
| `pdf-seaborn-ko` | English → Korean, 4 pages | 0 | 2 | figure labels replaced; review items: two lines of axis numbers left as they are in the page-2 figure, and "two decades" written as 20 years |
| `pdf-seaborn-p1-ja` | English → Japanese, page 1 | 0 | 2 | review items: a stray digit the extractor attaches to the citation line, and "two decades" written as 20 years |
| `pdf-seaborn-p1-ar` | English → Arabic, page 1 | 0 | 2 | same two review items; right-to-left page, sidebar moved to the right, `<bdi>` around the English citation |
| `epub-garden-ko` | English → Korean | 0 | 0 | cover and diagram text replaced; structure audit and epubcheck pass |
| `epub-garden-es` | English → Spanish | 0 | 0 | same script as the source, so leftover-English detection is skipped (reported) |
| `epub-garden-ar` | English → Arabic | 0 | 0 | `dir="rtl"`, right-to-left page progression, inline SVG kept left-to-right |

"Review items" (`[확인]`) are differences a person should look at; the ones above were checked and are correct translations.

### 0.1.1

Re-run on 2026-12-25 (Ubuntu 22.04, Python 3.12, Chromium 161 with its sandbox on, Noto CJK fonts, DejaVu for Arabic, epubcheck 5.1.0): the table above is unchanged, and the PDF pages look the same as those built by 0.1.0. `python3 tests/test_safety.py` covers listing limits, package contents, archive limits, source protection, the network block and the fallback typesetter.

As root in a container-like environment, Chromium cannot start its sandbox. The PDF skill then used the fallback typesetter for Korean, stopped for Arabic, and typeset Arabic normally with `--allow-unsandboxed`.

## Other documents used during development

Not bundled (licensing or size), so not part of the automatic run.

| Document | Target | Outcome |
|---|---|---|
| DeepSeek-R1 paper, 22 pages, many tables | Korean | 0 errors, 11 review items: unit conversions (600 → 60만), one citation written differently, figure text on page 1 |
| Normalizing Flows paper, pages 3–5, equation-heavy | Korean | 0 errors, 1 review item; every equation compared with the source image |
| LiCoEval paper, 5 pages, two columns, labelled figure | Korean | delivered; earlier format without paragraph IDs |
| *Moby-Dick*, *Children's Literature*, *Accessible EPUB 3* (EPUB 3 samples) | pseudo-translation, built as Korean and as Arabic | structure audit passes, no epubcheck errors that the source didn't have |

## Known limits found in testing

- The PyMuPDF fallback typesetter works for Japanese but could not shape Arabic (letters disconnected, text extraction incomplete). It now refuses right-to-left and Indic/Thai scripts instead of producing a broken PDF.
- Arabic was rendered with DejaVu because no Noto Arabic font was installed; install a proper font for production use.
- Diagrams whose arrows run left to right are not mirrored for right-to-left languages; labels stay in their boxes.
- Posters and other free-form pages are beyond the column typesetter. An earlier experiment translated a CDC poster by overpainting text regions with a one-off script; that script is not part of this repository yet, so the result is not claimed here.
- The checks verify structure, numbers, citations, glossary use and leftover source text. They do not verify meaning.
