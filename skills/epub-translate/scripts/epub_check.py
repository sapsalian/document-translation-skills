#!/usr/bin/env python3
"""번역 검수: 빠진 단위, 자리표시, 숫자, 용어, 남은 원문, 길이. 그다음 구조 검사(epub_reuse_audit)와 epubcheck."""
import argparse, json, re, shutil, subprocess, sys
from collections import Counter
from pathlib import Path
from statistics import median
from epub_core import Book, segments, check_tokens
from epub_build import load_tr
from lang import script_of, leftover

ap = argparse.ArgumentParser(); ap.add_argument("epub"); ap.add_argument("work", type=Path); ap.add_argument("out", nargs="?")
ap.add_argument("--skip-audit", action="store_true")
a = ap.parse_args(); W = a.work
b = Book(a.epub); segs = segments(b); tr, dup = load_tr(W)
errors = notes = 0
def err(t): global errors; errors += 1; print("[오류]", t)
def note(t): global notes; notes += 1; print("[확인]", t)
ids = {s["id"] for s in segs}
for i in dup: err(f"같은 번호가 두 번 번역됨: {i}")
for i in tr:
    if i not in ids: err(f"원문에 없는 번호: {i}")
miss = [s for s in segs if s["id"] not in tr]
by_doc = Counter(s["doc"] for s in miss)
for d, n in by_doc.items(): err(f"번역 없음: {d} 에서 {n}개 (예: {next(s['id'] for s in miss if s['doc'] == d)})")
plain = lambda t: re.sub(r"⟦[^⟧]*⟧", "", t)
nums = lambda t: Counter(x.replace(",", "") for x in re.findall(r"(?<![A-Za-z\u00C0-\u024F\d_.])\d[\d,]*(?:\.\d+)?", plain(t)))
terms = []
tf = W / "terms.txt"
if tf.exists():
    for l in tf.read_text(encoding="utf-8").splitlines():
        if "=" in l and not l.startswith("#"):
            en, ko = l.split("=", 1); kos = [k.strip() for k in ko.split(",") if k.strip()]; en = en.strip()
            # 로마자 원어는 낱말 단위(복수형 허용), 그 밖의 문자는 글자 그대로 찾는다
            pat = (r"(?<![\w-])" + re.escape(en).replace(r"\ ", r"[ -]") + r"(?:e?s|'s)?(?![\w-])") if en.isascii() else re.escape(en)
            terms.append((en, re.compile(pat, re.I), kos))
done = [(s, tr[s["id"]]) for s in segs if tr.get(s["id"]) not in (None, "=")]
SRC = script_of(" ".join(plain(s["text"]) for s, _ in done)); TGT = script_of(" ".join(plain(t) for _, t in done))
if done and SRC == TGT: print(f"원문과 번역이 같은 문자 체계({SRC})라 남은 원문 검사는 하지 못함. 직접 훑어볼 것")
ratios = []; tcount = 0; kept = 0
for s in segs:
    t = tr.get(s["id"])
    if t is None: continue
    if t == "=": kept += 1; continue
    src = s["text"]
    if s["kind"] not in ("attr", "ncx") and not s["kind"].startswith("meta"):
        for p in check_tokens(src, t): err(f"{s['id']} {p}")
    A, B = nums(src), nums(t)
    if A - B: note(f"{s['id']} 원문에만 있는 숫자: {', '.join(A - B)}  ↔ 번역에만: {', '.join(B - A) or '없음'}")
    for en, pat, kos in terms:
        if pat.search(plain(src)):
            tcount += 1
            if not any(k.replace(" ", "").casefold() in t.replace(" ", "").casefold() for k in kos): note(f"{s['id']} 용어 '{en}'의 번역 '{kos[0]}'이 없음")
    if SRC != TGT and (run := leftover(plain(t), SRC)): note(f"{s['id']} 번역되지 않은 원문: {run[:60]}")
    if len(plain(src)) > 120: ratios.append((len(re.sub(r"\s", "", plain(t))) / len(re.sub(r"\s", "", plain(src))), s["id"]))
if ratios:
    md = median(r for r, _ in ratios); print(f"글자 수 비율(번역/원문) 중앙값 {md:.2f}")
    for r, i in ratios:
        if r < md * .6 or r > md * 1.7: note(f"{i} 길이가 다른 단위와 크게 다름: 비율 {r:.2f} (빠지거나 덧붙인 문장이 있는지 볼 것)")
print(f"번역 단위 {len(segs)}개 중 번역 {len(segs) - len(miss) - kept}, 원문 유지(=) {kept}, 없음 {len(miss)}" + (f" / 용어 {tcount}곳 대조" if terms else ""))
if a.out and not a.skip_audit:
    here = Path(__file__).parent
    cmd = [sys.executable, str(here / "epub_reuse_audit.py"), a.epub, a.out]
    if (W / "image-map.json").exists(): cmd += ["--image-map", str(W / "image-map.json")]
    if (W / "css-changes.json").exists():
        for c in json.loads((W / "css-changes.json").read_text()): cmd += ["--allow-css-change", c]
    r = subprocess.run(cmd, capture_output=True, text=True); res = json.loads(r.stdout or "{}")
    if res.get("passed"): print(f"구조 검사 통과: 문서 {res['documents_compared']}개, 링크 {res['anchors_and_links']}, 그림 {res['images']}, 바뀌지 않은 리소스 {res['unchanged_resources']}")
    else: err(f"구조 검사 실패: {res.get('error') or r.stderr[-300:]}")
    import glob, os
    cands = [os.environ.get("EPUBCHECK_JAR", "")] + glob.glob(os.path.expanduser("~/.cache/epubcheck*/epubcheck.jar")) + glob.glob("/tmp/epubcheck*/epubcheck.jar")
    jar = next((c for c in cands if c and Path(c).is_file()), None); ec = shutil.which("epubcheck")
    if jar or ec:
        c = ([shutil.which("java"), "-jar", str(jar)] if jar else [ec]) + [a.out]
        r2 = subprocess.run(c, capture_output=True, text=True); out = r2.stdout + r2.stderr
        orig = subprocess.run(c[:-1] + [a.epub], capture_output=True, text=True); o2 = orig.stdout + orig.stderr
        cnt = lambda s: Counter(re.findall(r"^(ERROR|FATAL)\((\w+-\d+)\)", s, re.M))
        new = cnt(out) - cnt(o2)
        if new: err("epubcheck에서 원본에 없던 오류: " + ", ".join(f"{k[1]}×{v}" for k, v in new.items()) + "\n" + "\n".join(l for l in out.splitlines() if l.startswith(("ERROR", "FATAL")))[:800])
        else: print("epubcheck: 원본에 없던 오류 없음" + (f" (원본에 원래 있던 오류 {sum(cnt(o2).values())}개)" if cnt(o2) else ""))
    else: print("epubcheck: 설치되어 있지 않아 건너뜀")
print(f"결과: 오류 {errors}, 확인할 것 {notes}")
sys.exit(1 if errors else 0)
