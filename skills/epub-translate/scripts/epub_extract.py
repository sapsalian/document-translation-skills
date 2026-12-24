#!/usr/bin/env python3
"""EPUB을 번역 단위로 나눠 작업 폴더에 적는다.
  src/NN.txt      문서별 원문 (한 줄에 '번호|원문')
  inventory.json  문서·분량·그림 목록 (epub_workplan.py 입력)
  book.json       책 정보, 원본 SHA-256"""
import argparse, hashlib, json, re, sys
from pathlib import Path
from epub_core import Book, segments, local, untranslated, parse

ap = argparse.ArgumentParser(); ap.add_argument("epub"); ap.add_argument("work", type=Path)
a = ap.parse_args()
b = Book(a.epub); segs = segments(b); W = a.work; (W / "src").mkdir(parents=True, exist_ok=True)
by = {}
for s in segs: by.setdefault(s["doc"], []).append(s)
files = {}
for d, ss in by.items():
    key = ss[0]["id"].split("-")[0]; files[d] = f"src/{key}.txt"
    (W / files[d]).write_text(f"# {d}\n" + "".join(f"{s['id']}|{s['text']}\n" for s in ss), encoding="utf-8")
img_of = {}
for d in b.docs:
    raw = b.read(d).decode("utf-8", "replace")
    img_of[d] = [i for i in b.images if Path(i).name in raw]
words = lambda ss: sum(len(re.findall(r"[^\W\d_]+", re.sub(r"⟦[^⟧]*⟧", " ", s["text"]))) for s in ss if s["kind"] != "attr") 
inv = {"entries": [{"file": d, "group": d, "words": words(by.get(d, [])), "images": img_of.get(d, [])} for d in b.docs]}
(W / "inventory.json").write_text(json.dumps(inv, ensure_ascii=False, indent=1), encoding="utf-8")
meta = {k: [e.text for e in b.opf_root.iter() if local(e.tag) == k] for k in ("title", "creator", "language")}
info = {"source": str(Path(a.epub).resolve()), "sha256": hashlib.sha256(Path(a.epub).read_bytes()).hexdigest(), "bytes": Path(a.epub).stat().st_size,
        "opf": b.opf, "docs": len(b.docs), "segments": len(segs), "images": b.images, "font_obfuscation": b.drm, **meta}
(W / "book.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{meta['title'][:1]} / 언어 {meta['language'][:1]} / 문서 {len(b.docs)}개 / 번역 단위 {len(segs)}개 / 그림 {len(b.images)}개")
for d in b.docs:
    ss = by.get(d, []); print(f"  {files.get(d, '(글자 없음)'):12} {d}  단위 {len(ss)}  단어 {words(ss)}  그림 {len(img_of[d])}")
for n in b.ncx: print(f"  {files.get(n, ''):12} {n} (NCX 목차)")
print(f"  {files.get(b.opf, ''):12} {b.opf} (책 제목·설명)")
kept = [(d, t) for d in b.docs for t in untranslated(parse(b.read(d), d))]
if kept:
    print(f"번역 단위에 넣지 않은 SVG·수식 속 글자 {len(kept)}곳 (필요하면 직접 고치고 알릴 것):")
    for d, t in kept[:20]: print(f"  {d}: {t}")
