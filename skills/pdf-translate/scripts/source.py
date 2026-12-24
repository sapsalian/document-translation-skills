"""원본 PDF를 문단 단위로 나누는 공용 모듈."""
import re
from collections import Counter
from statistics import median
import pdfplumber

EN = re.compile(r"(?:(?![\U0001D400-\U0001D7FF])[^\W\d_]){3,}|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7a3]{2,}")   # 수학 기울임 글자(𝑜𝑙𝑑)는 낱말이 아니다
WORD = re.compile(r"[^\W\d_]{3,}|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7a3]")

def rows_of(words):
    rows = []
    for w in sorted(words, key=lambda w: ((w["top"] + w["bottom"]) / 2, w["x0"])):
        m = (w["top"] + w["bottom"]) / 2
        if rows and abs(m - rows[-1]["m"]) < 0.45 * max(w["bottom"] - w["top"], 6):
            rows[-1]["w"].append(w)
        else:
            rows.append({"m": m, "w": [w]})
    for r in rows: r["w"].sort(key=lambda w: w["x0"])
    return rows

def two_col(rows, width):
    """가운데 여백 양쪽에 본문이 있는 줄이 많으면 2단. 목차(점선+쪽번호)는 오른쪽 폭이 좁아 제외된다."""
    mid, both, cross = width / 2, 0, 0
    for r in rows:
        L = [w for w in r["w"] if w["x1"] < mid + 1]; R = [w for w in r["w"] if w["x0"] > mid - 1]
        if len(L) + len(R) < len(r["w"]): cross += 1; continue
        ink = lambda ws: sum(w["x1"] - w["x0"] for w in ws if EN.search(w["text"]))
        if L and R and R[0]["x0"] - L[-1]["x1"] > 7 and min(ink(L), ink(R)) > width * 0.15: both += 1
    return both >= 8 and both > cross

def line(ws):
    return {"x0": ws[0]["x0"], "x1": max(w["x1"] for w in ws), "top": min(w["top"] for w in ws), "bottom": max(w["bottom"] for w in ws),
            "size": median(w["size"] for w in ws), "text": " ".join(w["text"] for w in ws)}

def segment(lines):
    if not lines: return []
    # 수식 첨자만 모인 작은 줄은 문단을 끊지 않도록 뺀다. 낱말이 있는 작은 줄(각주 등)은 남긴다.
    big = Counter(round(l["size"], 1) for l in lines for _ in l["text"]).most_common(1)[0][0]
    lines = [l for l in lines if l["size"] >= .8 * big or WORD.search(l["text"])]
    if not lines: return []
    left = Counter(round(l["x0"]) for l in lines).most_common(1)[0][0]; right = sorted(l["x1"] for l in lines)[int(len(lines) * .8)]
    gaps = [b["top"] - a["top"] for a, b in zip(lines, lines[1:]) if 0 < b["top"] - a["top"] < 30]
    lead = median(gaps) if gaps else 12
    out = []
    for i, l in enumerate(lines):
        p = lines[i - 1] if i else None
        new = p is None or l["top"] - p["top"] > lead * 1.28 or abs(l["size"] - p["size"]) > .9 or re.match(r"[•▪■◦]", l["text"])
        if not new:
            ended = re.search(r"[.?!:]\W*$", p["text"])
            new = bool(ended and (6 < l["x0"] - left < 28 and p["x0"] - left < 6 or p["x1"] < right - .15 * (right - left)))
        (out.append([l]) if new else out[-1].append(l))
    return out

def load(path):
    """[{page, id, kind(글|수식), text, box}], 쪽 정보, 머리글/바닥글"""
    pages, segs = [], []
    with pdfplumber.open(path) as d:
        raw = []
        for p in d.pages:
            ws = [w for w in p.extract_words(extra_attrs=["size", "upright"], use_text_flow=False, x_tolerance_ratio=.18) if w["upright"]]
            for w in ws: w["text"] = re.sub(r"\(cid:\d+\)", "", w["text"])
            ws = [w for w in ws if w["text"]]
            raw.append((p, rows_of(ws)))
        # 여러 쪽에서 되풀이되는 위·아래 줄은 머리글/바닥글
        norm = lambda r: re.sub(r"\d+", "#", " ".join(w["text"] for w in r["w"]))
        cnt = Counter()
        for p, rows in raw:
            cnt.update({norm(r) for r in rows if r["m"] < p.height * .1 or r["m"] > p.height * .89})
        rep = {t for t, n in cnt.items() if n >= max(2, len(raw) * .3)}
        for n, (p, rows) in enumerate(raw, 1):
            edge = lambda r: r["m"] < p.height * .1 or r["m"] > p.height * .89
            body = [r for r in rows if not (edge(r) and (norm(r) in rep or re.fullmatch(r"\W*\d{1,4}\W*", " ".join(w["text"] for w in r["w"]))))]
            tc = two_col(body, p.width); mid = p.width / 2
            sizes = [round(w["size"], 1) for r in body for w in r["w"] for _ in w["text"]]
            pages.append({"w": p.width, "h": p.height, "words": sum(len(r["w"]) for r in rows), "images": len(p.images), "cols": 2 if tc else 1,
                          "size": Counter(sizes).most_common(1)[0][0] if sizes else None})
            # 옆단: 왼쪽 끝에서 시작해 넓은 틈 뒤에 본문이 오는 줄이 셋 이상이면 옆단이 있는 쪽으로 본다
            cutat = lambda ws: next((i for i in range(1, len(ws)) if ws[i]["x0"] - ws[i-1]["x1"] > 12 and ws[i]["x0"] > p.width * .25 and ws[0]["x0"] < p.width * .1), 0)
            side = sum(bool(cutat(r["w"])) for r in body) >= 3
            groups, L, R = [], [], []
            for r in body:
                if tc:
                    l = [w for w in r["w"] if (w["x0"] + w["x1"]) / 2 < mid]; q = [w for w in r["w"] if (w["x0"] + w["x1"]) / 2 >= mid]
                    if l and q and q[0]["x0"] - l[-1]["x1"] < 6:
                        groups += [L, R, [line(r["w"])]]; L, R = [], []
                    else:
                        if l: L.append(line(l))
                        if q: R.append(line(q))
                else:
                    cut = cutat(r["w"]) if side else 0
                    if cut or side and r["w"][0]["x0"] < p.width * .1 and r["w"][-1]["x1"] < p.width * .3:
                        R.append(line(r["w"][:cut] or r["w"]))
                        if cut: L.append(line(r["w"][cut:]))
                    else: L.append(line(r["w"]))
            groups += [L, R]; k = 0; merged = []
            for g in groups:                      # 연속된 전체 폭 줄은 합친다
                if merged and len(g) == 1 and len(merged[-1]) and g is not L and g is not R and g[0]["top"] > merged[-1][-1]["top"] and merged[-1][0]["x1"] > mid > merged[-1][0]["x0"]: merged[-1] += g
                elif g: merged.append(g)
            for g in merged:
                for s in segment(g):
                    t = ""
                    for l in s: t = t[:-1] + l["text"] if re.search(r"[a-z]-$", t) and re.match("[a-z]", l["text"]) else (t + " " + l["text"]).strip()
                    k += 1
                    tok = t.split(); wordy = sum(bool(EN.search(x)) for x in tok)
                    segs.append({"page": n, "id": f"{n}-{k:02d}", "kind": "글" if wordy >= max(1, .34 * len(tok)) else "수식", "text": t,
                                 "box": [min(l["x0"] for l in s), s[0]["top"], max(l["x1"] for l in s), s[-1]["bottom"]]})
    return segs, pages, sorted(rep)
