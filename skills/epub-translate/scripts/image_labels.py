#!/usr/bin/env python3
"""그림의 글자 영역만 덮고 번역 글자를 얹는다. 원본 그림은 건드리지 않고 작업폴더/images/<EPUB 안 경로>에 같은 형식으로 저장한다.
labels.json:
{ "EPUB/images/fig1.png": [ {"box": [x0, y0, x1, y1], "text": "번역\\n두 줄", "size": 28, "bold": false,
                             "align": "center", "color": "#000", "bg": "auto"} ] }
좌표는 그림의 픽셀. --words로 그림 속 글자 위치를 찾을 수 있다(tesseract가 있을 때)."""
import argparse, json, shutil, subprocess, sys, zipfile
from collections import Counter
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent)); from lang import profile, font_check
from epub_core import safe_names
FONTS = {}
def font(bold, size):
    """번역 언어의 민글꼴. fc-match가 그 언어 글자를 가진 글꼴을 고른다."""
    key = (bold, size)
    if key not in FONTS:
        name = f"{LANG['sans'][0]}:lang={LANG['lang'].split('-')[0]}:style={'Bold' if bold else 'Regular'}"
        path = subprocess.run(["fc-match", "-f", "%{file}\n%{fontformat}", name], capture_output=True, text=True).stdout.split("\n")[0]
        idx = 0
        if path.endswith(".ttc"):   # Noto CJK 묶음에서 언어에 맞는 얼굴(KR/JP/SC/TC)을 고른다
            want = LANG["sans"][0].split()[-1]
            for i in range(10):
                try:
                    if want in ImageFont.truetype(path, 10, index=i).getname()[0]: idx = i; break
                except OSError: break
        try: FONTS[key] = ImageFont.truetype(path, size, index=idx, layout_engine=ImageFont.Layout.RAQM if LANG["dir"] == "rtl" or LANG["script"] == "other" else ImageFont.Layout.BASIC)
        except Exception: sys.exit(f"{LANG['lang']} 글자를 그릴 글꼴을 찾을 수 없습니다: {name}")
    return FONTS[key]

def bg_of(im, box):
    x0, y0, x1, y1 = box; px = []
    for x in range(x0, x1): px += [im.getpixel((x, max(y0 - 1, 0))), im.getpixel((x, min(y1, im.height - 1)))]
    for y in range(y0, y1): px += [im.getpixel((max(x0 - 1, 0), y)), im.getpixel((min(x1, im.width - 1), y))]
    return Counter(px).most_common(1)[0][0]       # 상자 테두리 바깥 한 줄에서 가장 흔한 색

ap = argparse.ArgumentParser(); ap.add_argument("epub"); ap.add_argument("work", type=Path)
ap.add_argument("--words", metavar="그림경로", help="그림을 꺼내 글자 위치를 찾는다")
ap.add_argument("--lang", help="번역 언어 코드(그림에 글자를 얹을 때 필요)")
a = ap.parse_args(); z = zipfile.ZipFile(a.epub); safe_names(z)
if a.words:
    out = a.work / "images-src" / a.words; out.parent.mkdir(parents=True, exist_ok=True); out.write_bytes(z.read(a.words))
    im = Image.open(out); print(f"{out} {im.width}x{im.height}px (이 파일을 Read로 열어 눈으로 본다)")
    if shutil.which("tesseract"):
        r = subprocess.run(["tesseract", str(out), "-", "tsv"], capture_output=True, text=True).stdout.splitlines()[1:]
        for l in r:
            c = l.split("\t")
            if len(c) == 12 and c[11].strip() and float(c[10]) > 30:
                x, y, w, h = map(int, c[6:10]); print(f"[{x}, {y}, {x+w}, {y+h}] {c[11]}")
    else: print("tesseract가 없어 위치는 눈으로 잡는다")
    sys.exit()
LANG = profile(a.lang)
if (w := font_check(a.lang)): sys.exit(w)
DIR = {"direction": "rtl", "language": a.lang} if LANG["dir"] == "rtl" else {}
spec = json.loads((a.work / "labels.json").read_text(encoding="utf-8"))
for path, labels in spec.items():
    src = Image.open(BytesIO(z.read(path))); fmt = src.format; mode = src.mode
    im = src.convert("RGBA"); d = ImageDraw.Draw(im)
    for l in labels:
        box = [int(round(v)) for v in l["box"]]; x0, y0, x1, y1 = box
        bg = bg_of(im, box) if l.get("bg", "auto") == "auto" else l["bg"]
        d.rectangle(box, fill=bg)
        if not l.get("text"): continue
        size = int(l.get("size", (y1 - y0) * .7)); lines = l["text"].split("\n")
        while True:                                    # 상자에 들어갈 때까지 줄인다
            f = font(l.get("bold"), size); w = max(d.textlength(t, font=f, **DIR) for t in lines)
            if w <= x1 - x0 or size <= 8: break
            size -= 1
        if size < l.get("size", size): print(f"주의: {path}의 '{lines[0]}'을 {l.get('size')}px에서 {size}px로 줄임")
        lh = size * 1.2; top = (y0 + y1) / 2 - lh * len(lines) / 2
        for i, t in enumerate(lines):
            w = d.textlength(t, font=f, **DIR); al = l.get("align", "center")
            x = x0 if al == "left" else x1 - w if al == "right" else (x0 + x1 - w) / 2
            d.text((x, top + i * lh + lh / 2), t, font=f, fill=l.get("color", "#000"), anchor="lm", **DIR)
    out = a.work / "images" / path; out.parent.mkdir(parents=True, exist_ok=True)
    im = im.convert(mode if mode in ("RGB", "RGBA", "L", "P") else "RGB")
    kw = {"quality": 92, "subsampling": 0} if fmt == "JPEG" else {}
    if fmt == "JPEG" and im.mode != "RGB": im = im.convert("RGB")
    im.save(out, fmt, **kw)
    print(f"{path} → {out} ({fmt}, {im.width}x{im.height}, 원본과 같은 형식·크기)")
