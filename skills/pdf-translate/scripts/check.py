#!/usr/bin/env python3
"""원문 문단 번호를 기준으로 번역 누락, 문장 수, 숫자, 인용, 수식 번호를 대조한다."""
import argparse, json, re, subprocess, sys
from collections import Counter
from pathlib import Path
from statistics import median
from content import parse
from source import load
from lang import script_of, leftover
import unicodedata

ap = argparse.ArgumentParser()
ap.add_argument("pdf"); ap.add_argument("work", type=Path); ap.add_argument("out"); ap.add_argument("--pages", help="원문 중 번역한 쪽범위 (예 3-5)")
a = ap.parse_args()
segs, pinfo, _ = load(a.pdf); pages, skips = parse(a.work / "content.txt")
lay = a.work / "layout.json"; cfg = json.loads(lay.read_text(encoding="utf-8")) if lay.exists() else {}
lo, hi = (list(map(int, a.pages.split("-"))) * 2)[:2] if a.pages else (1, len(pinfo))
segs = [s for s in segs if lo <= s["page"] <= hi]
blocks = [b for p in pages for v in p.values() for b in v]
def _sc(ch):
    w = unicodedata.name(ch, "").split(" ")[0]; return "CJK" if w in ("CJK", "HIRAGANA", "KATAKANA") else w
SRC = script_of(" ".join(s["text"] for s in segs))
TGT = script_of(" ".join(re.sub(r"\$[^$]*\$|<[^>]+>|https?://\S+", " ", b["text"]) for b in blocks if b["kind"] not in ("ref", "eq", "code")))
errors = notes = 0
def err(t): global errors; errors += 1; print("[오류]", t)
def note(t): global notes; notes += 1; print("[확인]", t)

scan = [i for i, p in enumerate(pinfo, 1) if lo <= i <= hi and not p["words"]]
if scan: err(f"검사 못 함: {scan}쪽은 스캔본이라 글자 정보가 없음. 원본 이미지를 보며 문단과 숫자를 직접 대조할 것")

# 1. 문단 누락
def in_fig(s):
    x, y = (s["box"][0] + s["box"][2]) / 2, (s["box"][1] + s["box"][3]) / 2
    return any(f["page"] == s["page"] and f["box"][0] <= x <= f["box"][2] and f["box"][1] <= y <= f["box"][3] for f in cfg.get("figures", {}).values())
by = {s["id"]: s for s in segs}; used = Counter(i for b in blocks for i in b["ids"])
if segs and not used: sys.exit("content.txt에 문단 번호가 없어 대조할 수 없음. inspect_pdf.py --outline의 번호를 p[3-07]| 처럼 적을 것")
for i in used:
    if i not in by and int(i.split("-")[0]) not in scan: err(f"원문에 없는 문단 번호 [{i}]")
for i, why in skips.items():
    if i in used: err(f"[{i}] 번역과 skip이 중복됨")
    if i not in by and int(i.split("-")[0]) not in scan: err(f"원문에 없는 skip 번호 [{i}]")
    note(f"[{i}] 제외 사유 수동 확인: {why}")
for b in blocks:
    if not b["text"].strip(): err(f"{b['line']}행 빈 블록")
    if not b["ids"] and b["kind"] not in ("fig", "eq", "code", "cap"): note(f"{b['line']}행 원문 번호 없는 블록을 시각 대조할 것")
text = [s for s in segs if s["kind"] == "글" and not in_fig(s)]
miss = [s for s in text if s["id"] not in used and s["id"] not in skips]
for s in miss: err(f"누락: [{s['id']}] {s['text'][:70]}")
figleft = Counter(s["page"] for s in segs if in_fig(s) and s["id"] not in used and s["id"] not in skips)
for pg, n in figleft.items(): note(f"{pg}쪽 그림 안 글자 {n}줄은 처리 기록이 없음. 라벨로 바꿨거나 캡션에 풀었는지 눈으로 확인할 것")
if segs: print(f"문단: 원문 {len(text)}개 중 번역 {sum(s['id'] in used for s in text)}, 제외 {sum(s['id'] in skips for s in text)}, 누락 {len(miss)}")

# 2. 문단별 문장 수·길이·숫자·인용
def plain(b):
    t = b["text"]
    if b["kind"] == "fig": t = t.partition("|")[2]
    t = re.sub(r"\]\(https?://[^)]*\)", "]", t); t = re.sub(r"<[^>]+>", " ", t); t = re.sub(r"(?<![\w\\])_([^_]+)_(?!\w)", r"\1", t.replace("`", "").replace("**", "")); return re.sub(r"\\([_*{}$\[])", r"\1", t)
def sents(t, latin):
    """문장 수. 로마자 글은 약어를 빼고 '마침표+대문자'로, 그 밖의 글은 문장부호로 센다."""
    t = re.sub(r"\b(?:et al|e\.g|i\.e|cf|Fig|Figs|Eq|Sec|vs|resp|w\.r\.t|etc|[A-Z])\.", "", t)
    if latin: return len(re.findall(r"[a-z\d)\]”’\"][.?!][\"”’)]*(?=\s+[A-Z“(]|\s*$)", t))
    return len(re.findall(r"[^\s\d.][.?!](?=[\s”’)\]」』\"]|$)|[。？！؟।۔]", t))
nums = lambda t: Counter((x.replace(",", "").rstrip(".").lstrip("0") or "0") if "." not in x.rstrip(".") else x.rstrip(".") for x in re.findall(r"(?<![A-Za-z\u00C0-\u024F\d_.])\d[\d,]*(?:\.\d+)*", t))
CITE = r"((?!(?:January|February|March|April|May|June|July|August|September|October|November|December|In|Since|Figure|Table)\b)[A-Z][\w’'-]+)(?: et al\.?,?| (?:&|and) [A-Z][\w’'-]+)?,? \(?((?:19|20)\d\d[a-z]?)"
total = Counter(); rows = []
groups = []                                   # 같은 문단 번호를 나눠 가진 블록은 합쳐서 비교한다
for b in blocks:
    if b["kind"] in ("eq", "code") or not b["ids"]: continue
    g = {"kind": b["kind"], "ids": list(b["ids"]), "t": plain(b)}
    for h in [h for h in groups if set(h["ids"]) & set(g["ids"])]:
        groups.remove(h); g = {"kind": h["kind"], "ids": h["ids"] + [i for i in g["ids"] if i not in h["ids"]], "t": h["t"] + " " + g["t"]}
    groups.append(g)
for b in groups:
    src = [by[i] for i in b["ids"] if i in by]
    if not src: continue
    s = " ".join(x["text"] for x in src); s = re.sub(r"(\w)- (?=[a-z])", r"\1", s); t = b["t"]; mathy = "$" in t; tag = f"[{','.join(b['ids'])}]"
    cs, ct = (Counter((n.split("-")[-1], y) for n, y in re.findall(CITE, re.sub(r"(?<=[a-z])-\s+(?=[A-Z])", "-", v))) for v in (s, t))
    ns = Counter(n for g in re.findall(r"\[(\d+(?:[,–-]\s?\d+)*)\]", s) for n in re.findall(r"\d+", g)); nt = Counter(n for g in re.findall(r"\[(\d+(?:[,–-]\s?\d+)*)\]", t) for n in re.findall(r"\d+", g))
    total["저자·연도"] += sum(cs.values()); total["번호"] += sum(ns.values())
    if b["kind"] != "ref":
        for x, n in (cs - ct).items(): note(f"{tag} 인용이 번역에 없음: {x[0]} {x[1]}")
        for x, n in (ns - nt).items(): note(f"{tag} 인용이 번역에 없음: [{x}]")
    t2 = re.sub(r"\$[^$]*\$", " ", t) if b["kind"] != "html" else t
    A, B = nums(s), nums(t if b["kind"] == "html" else t); m = A - B
    if mathy or any(x["kind"] == "수식" for x in src): m = Counter({k: v for k, v in m.items() if len(k) > 1})
    if m or any(len(k) >= 2 for k in B - A): note(f"{tag} 원문에만 있는 숫자: {', '.join(m)}  ↔ 번역에만: {', '.join(B - A) or '없음'}")
    if b["kind"] in ("p", "c", "li", "abs", "foot", "fig"):
        x, y = sents(s, SRC == "LATIN"), sents(t, TGT == "LATIN")
        if y < x: note(f"{tag} 문장 수: 원문 {x}, 번역 {y}")
        if len(s) > 150 and not mathy: rows.append((len(re.sub(r"\s", "", t2)) / len(re.sub(r"\s", "", s)), tag))
if rows:
    md = median(r for r, _ in rows); print(f"글자 수 비율(번역/원문, 공백 제외) 중앙값 {md:.2f}")
    for r, tag in rows:
        if r < md * .72 or r > md * 1.5: note(f"{tag} 길이가 다른 문단과 크게 다름: 비율 {r:.2f}")
if segs:
    print(f"인용: 저자·연도 {total['저자·연도']}개, 번호 {total['번호']}개 대조" if sum(total.values()) else "인용: 검사 못 함(원문에서 알아본 인용이 없음)")

# 용어 일관성: terms.txt 한 줄에 "원어 = 번역어, 허용하는 다른 번역"
tf = a.work / "terms.txt"
if tf.exists() and segs:
    n = 0
    for l in tf.read_text(encoding="utf-8").splitlines():
        if "=" not in l or l.startswith("#"): continue
        en, kos = l.split("=", 1); kos = [k.strip() for k in kos.split(",") if k.strip()]
        if not en.strip() or not kos: err(f"잘못된 용어표 항목: {l}"); continue
        pat = (re.compile(re.escape(en.strip()), re.I) if re.search(r"[^\x00-\x7f]", en) else
               re.compile(r"(?<![\w-])" + re.escape(en.strip()).replace(r"\ ", r"[ -]") + r"(?:e?s)?(?![\w-])", re.I))
        for b in groups:
            if b["kind"] == "ref": continue
            s = " ".join(by[i]["text"] for i in b["ids"] if i in by)
            if pat.search(s):
                n += 1
                if not any(k.replace(" ", "").casefold() in b["t"].replace(" ", "").casefold() for k in kos): note(f"[{','.join(b['ids'])}] 용어 '{en.strip()}'의 번역 '{kos[0]}'이 없음")
    print(f"용어: {n}곳 대조")

# 3. 수식 번호
want = {m[1] for s in segs for m in re.finditer(r"\((\d{1,3})\)(?=\s*$)", s["text"]) if s["kind"] == "수식" or re.search(r"[=∼←]", s["text"])}
want |= {m[1] for s in segs if s["kind"] == "수식" for m in re.finditer(r"(?:^|\s)\((\d{1,3})\)(?=\s|$)", s["text"])}
have = {m[1] for b in blocks if b["kind"] == "eq" for m in [re.search(r"\|\s*\((\d+)\)\s*$", b["text"])] if m}
crop = any(b["kind"] == "fig" and not b["text"].partition("|")[2] for b in blocks)
if want or have:
    d = sorted(want - have, key=int); print(f"번호 있는 수식: 원문 {len(want)}, 번역 {len(have)}")
    if d: note(f"수식 번호가 번역에 없음: {', '.join(d)}" + (" (그림으로 잘라 넣은 수식이면 정상)" if crop else ""))

# 4. 완성된 PDF에 본문이 다 들어갔는지, 번역 안 된 영어가 남았는지
out = subprocess.run(["pdftotext", a.out, "-"], capture_output=True, text=True, check=True).stdout
def tcount(t):                         # 번역 언어 문자 체계의 글자 수 (수식 원문 제외)
    t = re.sub(r"\$[^$]*\$|<span class=tex>.*?</span>", " ", t)
    return sum(1 for ch in t if ch.isalpha() and _sc(ch) == TGT)
c1, c2 = sum(tcount(plain(b)) for b in blocks if b["kind"] != "eq"), tcount(out)
if c2 < c1 * .99: err(f"PDF에서 본문이 잘렸을 수 있음: 번역 글자 {c1}자 중 {c2}자만 있음")
else: print(f"PDF 글자 수 대조({TGT}): 예상 {c1}자, 추출 {c2}자 (내용별 대조는 별도 필요)")
flat = re.sub(r"[-\s\u200b\u00ad]", "", out)
for u in {re.sub(r"\\(.)", r"\1", x).rstrip(".,;") for b in blocks for x in re.findall(r"(?<!\]\()https?://[^\s<>()\u0080-\uffff]+", b["text"])}:
    if u.replace("&amp;", "&").replace("-", "") not in flat: err(f"URL이 PDF에서 깨져 보임: {u}")
if SRC == TGT: print(f"남은 원문 검사: 원문과 번역이 같은 문자 체계({SRC})라 건너뜀. 눈으로 확인할 것")
else:
    for b in blocks:
        if b["kind"] in ("ref", "code", "eq", "html"): continue
        if (r := leftover(re.sub(r"\$[^$]*\$", "", plain(b)), SRC)): note(f"{b['line']}행 번역되지 않은 원문: {r[:70]}")
print(f"결과: 오류 {errors}, 확인할 것 {notes}")
sys.exit(1 if errors else 0)
