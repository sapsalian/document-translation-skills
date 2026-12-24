#!/usr/bin/env python3
"""원본 요약. --outline: 문단 번호 목록, --links: 링크, --words 쪽 x0 y0 x1 y1: 영역 안 글자 좌표."""
import argparse, re, shutil, subprocess
import pdfplumber
from source import load

a = argparse.ArgumentParser()
a.add_argument("pdf"); a.add_argument("--outline", nargs="?", const="", metavar="쪽범위(예 3-5)"); a.add_argument("--links", action="store_true"); a.add_argument("--refs", metavar="쪽범위", help="참고문헌 쪽을 ref 블록으로 출력")
a.add_argument("--lang", help="번역할 언어 코드(ko, ja, ar …). 주면 그 언어 글꼴이 있는지 본다")
a.add_argument("--words", nargs=5, type=float, metavar=("PAGE", "X0", "Y0", "X1", "Y1"))
a = a.parse_args()
if a.words:
    n, *box = a.words
    with pdfplumber.open(a.pdf) as d:
        p = d.pages[int(n) - 1].crop(box)
        ws = p.extract_words(extra_attrs=["size", "upright"], keep_blank_chars=True)
        for w in ws:
            if w["upright"]: print(*(f"{w[k]:.1f}" for k in ("x0", "top", "x1", "bottom", "size")), w["text"])
        # 세로 글자는 낱자로 나오므로 같은 x의 글자를 아래에서 위로 잇는다
        col = {}
        for c in p.chars:
            if not c["upright"]: col.setdefault(round(c["x0"]), []).append(c)
        for cs in col.values():
            cs.sort(key=lambda c: -c["top"]); run = [cs[0]]
            for c in cs[1:] + [None]:
                if c and run[-1]["top"] - c["bottom"] < 4: run.append(c); continue
                print(*(f"{v:.1f}" for v in (min(x["x0"] for x in run), run[-1]["top"], max(x["x1"] for x in run), run[0]["bottom"], run[0]["x1"] - run[0]["x0"])), "[세로]", "".join(x["text"] for x in run))
                run = [c]
elif a.refs:
    # 줄바꿈으로 끊긴 URL을 PDF에 심긴 실제 링크 주소로 되살린다
    lo, hi = (list(map(int, a.refs.split("-"))) * 2)[:2]
    with pdfplumber.open(a.pdf) as d: uris = {h["uri"] for p in d.pages[lo-1:hi] for h in p.hyperlinks if h.get("uri")}
    key = lambda u: re.sub(r"[\s-]|[.,;]+$", "", u)
    known = {key(u): u for u in uris}
    def url(m):
        parts = m[0].split(" ")
        for n in range(len(parts), 0, -1):
            if (u := known.get(key("".join(parts[:n])))): return u + ("" if n == len(parts) else " " + " ".join(parts[n:])) + ("." if m[0].rstrip().endswith(".") and n == len(parts) else "")
        return m[0] + " [URL 확인]"
    page = 0
    for s in load(a.pdf)[0]:
        if not lo <= s["page"] <= hi: continue
        if s["page"] != page: page = s["page"]; print(f"# {page}쪽")
        t = re.sub(r"([_*{}$\\])", r"\\\1", s["text"]); t = t.replace("&", "&amp;").replace("<", "&lt;")
        t = re.sub(r"https?: ?//.*$", lambda m: url(re.match(r".*", m[0].replace("\\_", "_").replace("&amp;", "&"))), t)
        t = re.sub(r"\b(arXiv preprint(?: arXiv:[\d.]+\d)?|CoRR|Nature|Nat\.)(?=[,. ])", r"_\1_", t)
        print(f"ref[{s['id']}]|{t}")
elif a.links:
    with pdfplumber.open(a.pdf) as d:
        for i, p in enumerate(d.pages, 1):
            for h in p.hyperlinks:
                if h.get("uri"):
                    b = (max(h["x0"], 0), max(h["top"], 0), min(h["x1"], p.width), min(h["bottom"], p.height))
                    t = (p.crop(b).extract_text() or "").replace("\n", " ") if b[2] > b[0] and b[3] > b[1] else ""
                    print(f"{i}쪽 [{t}]({h['uri']})")
else:
    segs, pages, rep = load(a.pdf)
    if a.outline is not None:
        lo, hi = (list(map(int, a.outline.split("-"))) * 2)[:2] if a.outline else (1, len(pages))
        for s in segs:
            if lo <= s["page"] <= hi: print(f"[{s['id']}] {s['kind']} y{s['box'][1]:.0f} {s['text']}\n")
    else:
        for i, p in enumerate(pages, 1):
            print(f"{i}쪽 {p['w']:.0f}x{p['h']:.0f}pt 단어 {p['words']} 이미지 {p['images']} " + (f"{p['cols']}단 추정 본문 {p['size']}pt" if p["words"] else "글자 정보 없음(스캔본)"))
        if any(not p["words"] for p in pages): print("주의: 스캔본 쪽은 자동 대조를 할 수 없다. 이미지를 보고 옮기고 문단을 직접 세어 맞춘다.")
        for t in rep: print("머리글/바닥글:", t)
        if a.lang:
            from lang import font_check, profile
            w = font_check(a.lang); print(w or f"{a.lang} 글자는 이 글꼴로 나옴: " + subprocess.run(["fc-match", f"{profile(a.lang)['serif'][0]}:lang={a.lang.split('-')[0]}", "family"], capture_output=True, text=True).stdout.strip())
        print("Chrome", shutil.which("google-chrome") or shutil.which("chromium") or "없음(playwright 내장 사용)")
