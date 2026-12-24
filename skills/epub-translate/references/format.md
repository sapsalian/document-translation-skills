# Working folder format

| File | Written by | Content |
|---|---|---|
| `src/NN.txt` | extraction script | source text per document, one `ID|source` per line; the first `#` line is the path inside the EPUB |
| `tr/NN.txt` | translator | `ID|translation`; same file name as the source. May be split into several files; order doesn't matter |
| `terms.txt` | translator | `source term = translation, accepted alternative`; lines starting with `#` are notes |
| `labels.json` | translator | text replacement in images |
| `inventory.json` | extraction script (translator edits `group`) | input for work splitting |
| `book.json` | extraction script | source path, SHA-256, title, language |
| `images/`, `image-map.json`, `css-changes.json` | scripts | replaced images and the list of allowed changes |

## IDs

- `03-0012`: the 12th unit of the 3rd document. Documents are ordered by the spine (reading order), then documents outside the spine (navigation etc.).
- `N1-0003`: text in the NCX table of contents. `M-0001`: book title, description, subjects.
- IDs depend only on the source EPUB, so re-extraction gives the same IDs.

## Translation units

A unit is the text between block elements (paragraph, heading, list item, table cell, caption …) together with its inline tags. When blocks nest (e.g. nested lists), the outer and inner text are separate units. `alt`, `title`, `aria-label` and `aria-description` attributes are units of their own.

Placeholders:

| In the source | Meaning |
|---|---|
| `⟦1⟧…⟦/1⟧` | a tag with content (`<em>`, `<a>`, `<span>` …); its attributes are restored unchanged |
| `⟦2/⟧` | an empty tag or something kept whole (`<br/>`, `<img/>`, inline SVG or MathML) |

- Use every number exactly once. Keep nesting order (`⟦1⟧ ⟦2⟧ ⟦/2⟧ ⟦/1⟧`).
- Positions may move to fit the target word order: `As ⟦1⟧Chapter 2⟦/1⟧ explains` → `Como explica el ⟦1⟧capítulo 2⟦/1⟧`, `⟦1⟧2장⟦/1⟧에서 설명하듯`.
- `⟦` and `⟧` that occur in the source appear as `[[` and `]]`.
- Line breaks and runs of spaces in the source appear as one space. Leading and trailing whitespace is restored at assembly.
- You may write `&` and `<` literally; they are escaped at assembly.
- `ID|=` keeps the source text unchanged.

## labels.json

    {
      "OEBPS/images/cycle.png": [
        {"box": [128, 52, 776, 92], "text": "Figura 1. Ciclo del huerto en tres pasos", "size": 30, "bold": true, "color": "#222222"},
        {"box": [392, 316, 508, 346], "text": "Días 1–3", "size": 24, "color": "#555555", "align": "left"}
      ]
    }

- Paths are full paths inside the EPUB; coordinates are image pixels (origin top-left).
- Make `box` a few pixels larger than the original text on each side without touching lines or arrows. The cover color is picked from just outside the box. On gradients or photos set `"bg": "#rrggbb"` or don't cover.
- `\n` in `text` breaks lines. If the text is wider than the box it is shrunk and reported. An empty `text` only erases.
- The font is a sans-serif for `--lang` (the matching regional Noto Sans CJK for Chinese, Japanese, Korean; Noto Sans or DejaVu Sans otherwise). The script stops if no font for that language is installed.
- Right-to-left languages are drawn from the right. Diagrams whose arrows run left to right are not mirrored, so keep labels in their original boxes.
