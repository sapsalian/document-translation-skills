# Working folder format

The working folder holds `content.txt`, `layout.json` and `terms.txt` (glossary, one entry per line: `source term = translation, accepted alternative`).

## content.txt

One line is one block: `kind[source paragraph IDs]|content`. Lines starting with `@` choose the placement. Blank lines and lines starting with `#` are ignored.

    @page              new page
    @top               top of the page, full width (title, wide figures)
    @left / @right     pinned to the top of the left / right column (column-wide figures, tables)
    @footL / @footR    bottom of the left / right column (footnotes)
    @side              sidebar in the left margin (journal info etc.)
    @body              body text; flows through columns and pages (default after @page)

Use the IDs printed by `inspect_pdf.py --outline`. Several IDs: `p[3-17,4-01]|`; a range: `html[5-03..5-09]<<`. If you split one paragraph into two blocks, give both the same ID. Paragraphs you leave out go in `skip|2-04|reason`. Lines classified as equations (`수식`) and text inside `layout.json` figure boxes are not counted as missing, but pages with unhandled figure text are reported as `[확인]`.

| kind | use |
|---|---|
| title, author, affil | title, authors, affiliations (line break `<br>`) |
| abs | abstract |
| h1, h2, h3 | section headings |
| p / c | paragraph / continuation paragraph without indent (e.g. after an equation or page break) |
| li | bullet item |
| eq | display equation: `eq|LaTeX|(5)`; number optional; shrunk to 75 % at most if wider than the column |
| ref | bibliography entry; one entry per block so in-text citations link to it |
| foot | footnote |
| fig | `fig[2-07]|f1|Figure 1. Caption`; `f1` is a figure name in layout.json; caption optional |
| cap | table caption |
| code | code; `code[2-02]<<` then lines up to `>>` are printed verbatim |
| html | raw HTML; one line, or `html<<` … `>>` |

Table example:

    cap[3-12]|<b>Table I</b><br>Performance by model
    html[3-13..3-16]<<
    <table><tr class=h><td class=l>Model<td>Score</tr>
    <tr><td class=l>A [3]<td>33.6</tr></table>
    >>

Table cells don't wrap. If long text makes a table wider than the column, use `<table class=wrap>`. `tr class=h` draws a rule below the row, `td class=l` aligns left, `td class=v` is a vertical merged cell (wrap its text in `<span>`).

Inline formatting: `**bold**`, `_emphasis_` (sans/gothic for Chinese, Japanese, Korean; italic otherwise), `` `code` ``, `{Small Caps}`, `$math$`, `[text](https://url)`, `<sup>1</sup>`, `<sub>`, `<u>`, `<bdi>` (an English phrase inside right-to-left text). Escape literal `_ * { } $` with `\`. Write `<` and `&` as `&lt;` and `&amp;`; inside backticks and `$` this is automatic. `html` blocks get no inline formatting; write math there as `<span class=tex>LaTeX</span>`. A paragraph starting with `**Run-in heading**` gets extra space above. URLs and DOIs become links automatically.

The default Chromium typesetter renders math with KaTeX. The PyMuPDF fallback can only reproduce what matplotlib mathtext supports; for anything else keep the original equation as an image or use Chromium. Bold symbols: `\mathbf{z}`; bold Greek: `\boldsymbol{\xi}`; multi-line: `\begin{aligned}…\end{aligned}`.

## layout.json

    {
      "lang": "ko",
      "title": "Document title (PDF metadata)",
      "columns": 2,
      "margin": [48, 49, 62, 49],
      "gutter": 12,
      "font_size": "auto",
      "font_shrink": 0.4,
      "lh_max": 1.66,
      "lh_min": 1.46,
      "paragraph": "indent",
      "headings": "center",
      "header": "running header",
      "footer": "running footer",
      "page_number": "bottom",
      "first_page_number": 1,
      "stamp": "arXiv:2408.02487v3 [cs.SE] 25 Feb 2025",
      "repeat": ["logo"],
      "side": {"x": 28, "y": 196, "width": 128},
      "figures": {
        "f1": {
          "page": 2,
          "box": [48, 50, 566, 148],
          "labels": [
            {"box": [85, 70.5, 165, 90.5], "text": "StarCoder\n학습 데이터셋", "size": 8.2, "style": "sans"},
            {"box": [172, 384, 182, 407], "text": "신호", "size": 8, "style": "sans vertical"}
          ]
        }
      }
    }

- `lang` is the target language code (`ko`, `ja`, `zh-CN`, `en`, `es`, `ar` …) and is required (or pass `--lang` to build.py). It decides fonts, starting size, line-spacing range, line-breaking rules and writing direction. `lh_max` / `lh_min` override the language defaults.
- Everything else is optional. `margin` is top, right, bottom, left in pt. Page size follows the source.
- `font_size` is normally `auto`; a number sets the starting size.
- `paragraph`: `indent` or `space` (gap between paragraphs).
- `headings`: h1 `center` (serif, centered) or `left` (bold sans). In right-to-left languages `left` means the start side (right).
- `page_number`: `bottom` (centered), `right` (right of the footer) or `none`.
- `repeat`: figures placed at their original position; `"logo"` on every page, `"logo@1"` on page 1 only.
- `side`: position and width of `@side`.
- `stamp`: vertical text in the left margin of the first page.
- A figure's `page` is the page number in the source PDF. Label `style` combines `sans`, `bold`, `left`, `right`, `vertical` separated by spaces; default is serif, centered. `color` sets text color and `bg` the cover color (normally detected automatically). An empty `text` only erases.

## Mixed layouts and general documents

- `columns`: 1, 2 or `"auto"` (majority guess from the source; verify by eye).
- `body_font`: `"sans"` or the default `"serif"`. You may set `font_size` to match the source body size. Recreate complex formatting (titles, tables, lists) with safe HTML blocks.
- `page_number: "none"` avoids adding page numbers the source lacks.
- `page_overrides` maps a 1-based `@page` index to overrides of `columns`, `size` ([width, height] pt), `margin`, `gutter`, `paragraph`, `headings`, `header`, `footer`, `page_number`, `body_font`, `side`. When the number of `@page`s equals the source page count, sizes follow the source automatically; set `size` when translating only some pages or for exceptions.

Example:

    {
      "lang": "de",
      "columns": 1,
      "body_font": "sans",
      "font_size": 11,
      "paragraph": "space",
      "headings": "left",
      "page_number": "none",
      "page_overrides": {
        "2": {"columns": 2, "size": [841.89, 595.28], "margin": [40, 40, 40, 40]}
      }
    }

- Make one `@page` per source page; output may gain pages. A paragraph crossing pages carries both IDs in the same chunk.
- Record what happened to source IDs inside figures too. If you translated them in a caption, put the ID on that block; if you only replaced labels in the figure, write `skip|ID|translated as label in figure f1, checked visually`. Don't skip readable text without a reason.
- `html` only contains static markup you wrote yourself. Never run HTML or JavaScript taken from the source; escape it as text. No external resources or scripts.
- Documents the default typesetter can't reproduce (three or more columns, complex grids, forms, mixed directions, scans) are rebuilt region by region. Preserve tables, figures, page size and reading order first, and record visual differences and losses.

Fallback typesetter: rectangular HTML tables are redrawn cell by cell using `width` and colgroup/cell widths. Merged cells and complex HTML go through PyMuPDF's basic HTML handling, so check their shape, row heights and links yourself.
