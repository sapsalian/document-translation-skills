#!/usr/bin/env python3
"""번역을 시작하기 전에 필요한 프로그램과 글꼴이 있는지 본다. 아무것도 설치하거나 내려받지 않는다."""
import argparse, importlib.util, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from lang import profile, font_check

ap = argparse.ArgumentParser(); ap.add_argument("--lang", required=True, help="번역 언어 코드(ko, ja, en, es, ar …)")
a = ap.parse_args(); profile(a.lang); errors = notes = 0
def err(t): global errors; errors += 1; print("[오류]", t)
def note(t): global notes; notes += 1; print("[확인]", t)
has = lambda module: importlib.util.find_spec(module) is not None

if sys.version_info < (3, 10): err(f"Python 3.10 이상이 필요함 (지금 {sys.version.split()[0]})")
if not has("lxml"): err("Python 패키지 없음: lxml")
# 아래는 그림 속 글자를 바꿀 때만 필요하다
if not has("PIL"): note("Python 패키지 없음: Pillow. 그림 속 글자를 바꿀 수 없음")
if not (shutil.which("fc-list") and shutil.which("fc-match")): note("프로그램 없음: fc-list, fc-match (Fontconfig). 그림 속 글자를 바꿀 수 없음")
elif w := font_check(a.lang): note(w)
print(f"사전 점검: 오류 {errors}, 확인할 것 {notes}")
sys.exit(1 if errors else 0)
