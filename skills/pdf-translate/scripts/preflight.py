#!/usr/bin/env python3
"""번역을 시작하기 전에 필요한 프로그램과 글꼴이 있는지 본다. 아무것도 설치하거나 내려받지 않는다."""
import argparse, importlib.util, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from lang import profile, font_check

ap = argparse.ArgumentParser(); ap.add_argument("--lang", required=True, help="번역 언어 코드(ko, ja, en, es, ar …)")
a = ap.parse_args(); LANG = profile(a.lang); errors = notes = 0
def err(t): global errors; errors += 1; print("[오류]", t)
def note(t): global notes; notes += 1; print("[확인]", t)
has = lambda module: importlib.util.find_spec(module) is not None

def chromium():
    """build.py와 같은 순서로 샌드박스를 켠 Chromium을 실제로 띄워 본다. 되면 None, 안 되면 이유."""
    if not has("playwright"): return "Playwright 미설치"
    from playwright.sync_api import sync_playwright
    blocked = False
    with sync_playwright() as p:
        for exe in dict.fromkeys([shutil.which("google-chrome"), shutil.which("chromium"), None]):
            try: p.chromium.launch(executable_path=exe, chromium_sandbox=True).close(); return None
            except Exception as e: blocked = blocked or "sandbox" in str(e).lower()
    return "이 환경에서는 Chromium 샌드박스를 켤 수 없음" if blocked else "Chromium 실행 파일 없음 또는 시작 실패"

if sys.version_info < (3, 10): err(f"Python 3.10 이상이 필요함 (지금 {sys.version.split()[0]})")
for module, package in (("pdfplumber", "pdfplumber"), ("PIL", "Pillow")):
    if not has(module): err(f"Python 패키지 없음: {package}")
for command in ("pdftoppm", "pdftotext"):
    if not shutil.which(command): err(f"프로그램 없음: {command} (Poppler)")
if not shutil.which("fc-list"): err("프로그램 없음: fc-list (Fontconfig)")
elif w := font_check(a.lang): err(w)
if why := chromium():
    fallback = all(map(has, ("fitz", "lxml")))
    if LANG["dir"] == "rtl" or not fallback: err(f"조판할 수 없음: {why}" + ("" if fallback else ", 대체 조판용 PyMuPDF·lxml도 없음"))
    else: note(f"{why}. PyMuPDF 대체 조판을 쓰게 되며 링크·표·수식이 덜 정확함" + ("" if has("matplotlib") else " (matplotlib이 없어 수식은 그리지 못함)"))
print(f"사전 점검: 오류 {errors}, 확인할 것 {notes}")
sys.exit(1 if errors else 0)
