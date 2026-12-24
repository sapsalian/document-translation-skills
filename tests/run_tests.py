#!/usr/bin/env python3
"""Regression tests: rebuild every case in tests/cases from the fixtures and require zero errors.

    python3 tests/run_tests.py            # all cases
    python3 tests/run_tests.py epub       # cases whose name contains "epub"

PDF cases need Chromium (Playwright) and the target-language fonts; EPUB cases need lxml and Pillow,
and use epubcheck if it is installed (EPUBCHECK_JAR or ~/.cache/epubcheck*/epubcheck.jar).
"""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF, EPUB = ROOT / "skills/pdf-translate/scripts", ROOT / "skills/epub-translate/scripts"
FIX = ROOT / "tests/fixtures"


def run(cmd):
    r = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def result_line(out):
    m = re.search(r"결과: 오류 (\d+), 확인할 것 (\d+)", out)   # "Result: N errors, M review items"
    return (int(m[1]), int(m[2])) if m else (None, None)


def first_page(src, dst):
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter(); w.add_page(PdfReader(src).pages[0]); w.write(dst)


def pdf_case(case, tmp):
    work = tmp / "work"; shutil.copytree(case, work)
    src = FIX / "seaborn-joss.pdf"
    if "-p1-" in case.name:
        first_page(src, tmp / "src.pdf"); src = tmp / "src.pdf"
    out = tmp / "out.pdf"
    code, log = run([PDF / "build.py", src, work, "-o", out])
    if code or not out.exists(): return False, "build failed\n" + log[-1500:]
    code, log = run([PDF / "check.py", src, work, out])
    return result_line(log)[0] == 0, log


def epub_case(case, tmp):
    work = tmp / "work"; lang = case.name.rsplit("-", 1)[1]
    src = FIX / "small-garden.epub"
    code, log = run([EPUB / "epub_extract.py", src, work])
    if code: return False, log
    for item in case.iterdir():
        (shutil.copytree if item.is_dir() else shutil.copy)(item, work / item.name)
    out = tmp / "out.epub"
    for cmd in ([EPUB / "image_labels.py", src, work, "--lang", lang],
                [EPUB / "epub_build.py", src, work, "-o", out, "--final", "--lang", lang]):
        code, log = run(cmd)
        if code: return False, log
    code, log = run([EPUB / "epub_check.py", src, work, out])
    return code == 0 and result_line(log)[0] == 0, log


def main():
    pick = sys.argv[1] if len(sys.argv) > 1 else ""
    shared = [(ROOT / f"skills/{s}/scripts/lang.py").read_bytes() for s in ("pdf-translate", "epub-translate")]
    failed = 0
    if shared[0] != shared[1]:
        print("FAIL lang.py copies differ between the two skills"); failed += 1
    for case in sorted((ROOT / "tests/cases").iterdir()):
        if pick not in case.name: continue
        with tempfile.TemporaryDirectory() as t:
            ok, log = (pdf_case if case.name.startswith("pdf") else epub_case)(case, Path(t))
        err, rev = result_line(log)
        print(f"{'PASS' if ok else 'FAIL'} {case.name}  errors={err} review={rev}")
        if not ok:
            failed += 1; print("    " + "\n    ".join(log.strip().splitlines()[-25:]))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
