"""content.txt 읽기. build.py와 check.py가 함께 쓴다."""
import collections, re, sys

KINDS = {"title", "author", "affil", "abs", "h1", "h2", "h3", "p", "c", "li", "ref", "foot", "cap", "fig", "eq", "html", "code"}
SLOTS = {"top", "left", "right", "footL", "footR", "side", "body"}

def ids(s, ln=0):
    out = []
    for part in filter(None, (x.strip() for x in (s or "").split(","))):
        m = re.fullmatch(r"(\d+)-(\d+)(?:\.\.(?:\1-)?(\d+))?", part)
        if not m: sys.exit(f"{ln}행: 문단 번호 형식이 잘못됨 '{part}' (예: 3-07 또는 3-07..3-09)")
        out += [f"{m[1]}-{k:02d}" for k in range(int(m[2]), int(m[3] or m[2]) + 1)]
    return out

def parse(path):
    """쪽별 {자리: [{kind, ids, text, line}]}, 그리고 skip한 {번호: 이유}"""
    pages, skips, cur, slot, raw = [], {}, None, "body", None
    for ln, l in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if raw is not None:
            if l.strip() == ">>": raw["text"] = "\n".join(raw["text"]); cur[slot].append(raw); raw = None
            else: raw["text"].append(l)
            continue
        if not l.strip() or l.startswith("#"): continue
        if l.startswith("@page"):
            cur = collections.defaultdict(list); pages.append(cur); slot = "body"; continue
        if l.startswith("skip|"):
            _, i, why = (l.split("|", 2) + ["", ""])[:3]
            if not why.strip(): sys.exit(f"{ln}행: skip에는 이유가 필요합니다")
            skips.update(dict.fromkeys(ids(i, ln), why)); continue
        if cur is None: sys.exit(f"{ln}행: @page가 먼저 와야 합니다")
        if l[0] == "@":
            slot = l[1:].strip()
            if slot not in SLOTS: sys.exit(f"{ln}행: 알 수 없는 자리 @{slot}")
            continue
        m = re.match(r"([a-z]+\d?)(?:\[([^\]]*)\])?(\||<<)(.*)", l)
        if not m or m[1] not in KINDS: sys.exit(f"{ln}행: 알 수 없는 블록 '{l[:30]}'")
        b = {"kind": m[1], "ids": ids(m[2], ln), "text": m[4], "line": ln}
        if m[3] == "<<":
            if m[1] not in ("html", "code"): sys.exit(f"{ln}행: <<는 html과 code에만 씁니다")
            b["text"] = []; raw = b
        else: cur[slot].append(b)
    if raw is not None: sys.exit(f"{raw['line']}행: << 블록이 >>로 닫히지 않았습니다")
    if not pages: sys.exit("content.txt에 @page가 없습니다")
    return pages, skips
