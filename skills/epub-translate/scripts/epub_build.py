#!/usr/bin/env python3
"""원본 EPUB에 번역(tr/*.txt)과 수정한 그림(images/)을 입혀 새 EPUB을 만든다.
번역이 없는 단위는 원문을 남기고 개수를 알린다. --final이면 하나라도 없을 때 만들지 않는다."""
import argparse, json, re, sys, zipfile
from pathlib import Path
from lxml import etree
from epub_core import Book, segments, decode, check_tokens, local, XHTML

def load_tr(W):
    tr = {}; dup = []
    for f in sorted((W / "tr").glob("*.txt")):
        for ln, l in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not l.strip() or l.startswith("#"): continue
            i, sep, t = l.partition("|")
            if not sep: sys.exit(f"{f.name} {ln}행: '번호|번역' 형식이 아님")
            if i in tr: dup.append(i)
            tr[i.strip()] = t.strip()
    return tr, dup

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("epub"); ap.add_argument("work", type=Path); ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--final", action="store_true", help="번역이 빠진 단위가 있으면 만들지 않는다")
    ap.add_argument("--lang", required=True, help="번역 언어 코드(ko, ja, zh-CN, en, es, ar …)")
    ap.add_argument("--keep-all", action="store_true", help="한국어가 낱말 중간에서 줄바꿈되지 않게 모든 CSS 끝에 규칙 한 줄을 더한다(사용자가 원할 때만)")
    a = ap.parse_args(); W = a.work
    if Path(a.out).resolve() == Path(a.epub).resolve(): sys.exit("결과 파일이 원본과 같은 경로입니다. 원본을 덮어쓰지 않도록 -o에 다른 이름을 적으세요.")
    sys.path.insert(0, str(Path(__file__).parent)); from lang import profile
    LANG = profile(a.lang)
    if a.keep_all and LANG["break"] != "keep-all": print(f"주의: --keep-all은 한국어용입니다. {a.lang}에는 효과가 없거나 줄바꿈을 해칠 수 있습니다")
    b = Book(a.epub); segs = segments(b); tr, dup = load_tr(W)
    if dup: sys.exit("같은 번호가 두 번 번역됨: " + ", ".join(dup[:10]))
    missing = [s["id"] for s in segs if s["id"] not in tr]
    bad = []
    for s in segs:
        t = tr.get(s["id"])
        if t is None or t == "=": continue
        if s["kind"] not in ("attr", "ncx") and not s["kind"].startswith("meta"):
            p = check_tokens(s["text"], t)
            if p: bad.append(f"{s['id']}: {'; '.join(p)}")
        elif "⟦" in t: bad.append(f"{s['id']}: 이 단위에는 자리표시를 쓰지 않음")
    if bad: sys.exit("자리표시 오류로 만들지 않습니다:\n" + "\n".join(bad[:30]))
    if missing and a.final: sys.exit(f"번역이 빠진 단위 {len(missing)}개: {', '.join(missing[:15])} …")
    # 속성 → 글자 순서로 입힌다. 글자를 되돌릴 때 속성이 이미 바뀐 태그를 복사해야 하므로.
    order = sorted(segs, key=lambda s: s["kind"] != "attr")
    for s in order:
        t = tr.get(s["id"])
        if t is None or t == "=": continue
        if s["kind"] == "attr": s["node"].set(s["attr"], t)
        elif s["kind"] == "ncx" or s["kind"].startswith("meta"): s["node"].text = t
        else: decode(s, t)
    roots = {}
    for s in segs: roots[s["doc"]] = s["root"]
    roots[b.opf] = b.opf_root
    # 언어 표시
    for d in b.docs:
        r = roots.get(d)
        if r is not None and local(r.tag) == "html":
            ks = [k for k in ("lang", "{http://www.w3.org/XML/1998/namespace}lang") if r.get(k)] or ["lang", "{http://www.w3.org/XML/1998/namespace}lang"]
            for k in ks: r.set(k, a.lang)
            if LANG["dir"] == "rtl":
                r.set("dir", "rtl")
                for e in r.iter():   # 그림 속 좌표는 왼쪽부터 쓴 것이므로 SVG는 원래 방향을 지킨다
                    if local(e.tag) == "svg" and not e.get("direction"): e.set("direction", "ltr")
                    elif local(e.tag) == "math" and not e.get("dir"): e.set("dir", "ltr")
            elif r.get("dir") == "rtl": r.set("dir", "ltr")
    for e in b.opf_root.iter():
        if local(e.tag) == "language": e.text = a.lang; break
    for e in b.opf_root.iter():   # 책장 넘김 방향
        if local(e.tag) == "spine":
            if LANG["dir"] == "rtl": e.set("page-progression-direction", "rtl")
            elif e.get("page-progression-direction") == "rtl": e.set("page-progression-direction", "ltr")
    css = [m["path"] for m in b.manifest.values() if m["type"] == "text/css"] if a.keep_all else []
    RULE = b"\n/* keep-all line breaking for Korean */\nbody{word-break:keep-all;overflow-wrap:break-word}\n"
    json.dump(css, open(W / "css-changes.json", "w"))
    if a.keep_all and not css: print("주의: CSS 파일이 없어 --keep-all을 적용하지 못함")
    imgdir = W / "images"
    with zipfile.ZipFile(a.out, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), b.read("mimetype"), compress_type=zipfile.ZIP_STORED)
        for info in b.z.infolist():
            n = info.filename
            if n == "mimetype": continue
            if n in roots:
                orig = b.read(n); head = re.match(rb"\s*(<\?xml[^>]*\?>\s*)?(<!DOCTYPE[^>]*>\s*)?", orig)[0]
                data = head + etree.tostring(roots[n], encoding="utf-8")
            elif (imgdir / n).is_file(): data = (imgdir / n).read_bytes()
            elif n in css: data = b.read(n) + RULE
            else: data = b.read(n)
            z.writestr(n, data, compress_type=zipfile.ZIP_DEFLATED if not n.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".mp3", ".mp4")) else zipfile.ZIP_STORED)
    done = len(segs) - len(missing)
    print(f"{a.out}: 번역 단위 {len(segs)}개 중 {done}개 반영" + (f", 원문으로 남은 단위 {len(missing)}개 (진행본)" if missing else ""))
    swapped = [str(p.relative_to(imgdir)) for p in imgdir.rglob("*") if p.is_file()] if imgdir.exists() else []
    if swapped:
        json.dump({p: p for p in swapped}, open(W / "image-map.json", "w"), ensure_ascii=False)
        print(f"그림 교체 {len(swapped)}개 → image-map.json")
