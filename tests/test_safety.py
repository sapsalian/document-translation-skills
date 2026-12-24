#!/usr/bin/env python3
"""Checks that need no browser: listing limits, package contents, archive limits, source protection.
Run: python3 tests/test_safety.py  (needs lxml; the PDF checks are skipped without pdfplumber, Pillow and PyMuPDF)"""
import hashlib, http.server, importlib.util, json, re, shutil, subprocess, sys, tempfile, threading, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF, EPUB = ROOT / "skills/pdf-translate/scripts", ROOT / "skills/epub-translate/scripts"
FIX = ROOT / "tests/fixtures"
sys.path.insert(0, str(EPUB))
import epub_core


has = lambda *modules: all(importlib.util.find_spec(m) for m in modules)


def run(*cmd):
    r = subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


class Listing(unittest.TestCase):
    """Limits from https://developers.openai.com/plugins/deploy/submission-errors (final directory submission)."""
    ui = json.loads((ROOT / "platforms/openai/plugin.json").read_text(encoding="utf-8"))["extensions"]["com.openai"]["interface"]

    def icon(self, path):
        x, y, w, h = map(float, re.search(r'viewBox="([^"]+)"', path.read_text(encoding="utf-8"))[1].split())
        self.assertEqual(w, h); self.assertGreaterEqual(w, 48)

    def test_text_limits(self):
        for key, limit in (("displayName", 30), ("shortDescription", 30), ("longDescription", 4000), ("developerName", 80)):
            self.assertTrue(0 < len(self.ui[key]) <= limit, key)
        self.assertLessEqual(len(self.ui["defaultPrompt"]), 3)
        self.assertTrue(all(0 < len(p) <= 128 for p in self.ui["defaultPrompt"]))
        self.assertTrue(all(0 < len(c) <= 120 for c in self.ui["capabilities"]))

    def test_icons(self):
        for key in ("logo", "composerIcon"): self.icon(ROOT / "platforms/openai" / self.ui[key])
        for s in (PDF, EPUB): self.icon(s.parent / "assets/icon.svg")

    def test_products(self):
        for s in (PDF, EPUB):
            text = (s.parent / "agents/openai.yaml").read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"^  - (\w+)$", text, re.M), ["CHAT", "CODEX"])


class Packages(unittest.TestCase):
    dist = ROOT / "dist"

    def test_checksums(self):
        raw = (self.dist / "SHA256SUMS").read_bytes()
        self.assertNotIn(b"\r", raw)
        sums = dict(reversed(l.split("  ")) for l in raw.decode().splitlines())
        self.assertEqual(set(sums), {p.name for p in self.dist.iterdir()} - {"SHA256SUMS"})
        for name, digest in sums.items():
            self.assertEqual(hashlib.sha256((self.dist / name).read_bytes()).hexdigest(), digest, name)

    def test_packages_match_source(self):
        with zipfile.ZipFile(self.dist / "document-translation-skills-openai.zip") as z:
            for n in z.namelist():
                src = ROOT / n if n.startswith("skills/") or n in ("LICENSE", "THIRD_PARTY_NOTICES.md") else ROOT / "platforms/openai" / n
                self.assertEqual(z.read(n), src.read_bytes(), f"{n}: run scripts/package.py")
            self.assertIn("assets/icon.svg", z.namelist())


class Archives(unittest.TestCase):
    def names(self, *infos):
        class Z:
            def infolist(self): return infos
            def namelist(self): return [i.filename for i in infos]
        return epub_core.safe_names(Z())

    def info(self, name, size=1):
        i = zipfile.ZipInfo(name); i.file_size = size; return i

    def test_normal(self): self.assertEqual(self.names(self.info("a.xhtml")), ["a.xhtml"])

    def test_rejected(self):
        big = epub_core.MAX_FILE
        for infos in ([self.info("../a")], [self.info("/a")], [self.info("C:/a")], [self.info("a", big + 1)],
                      [self.info(str(i), big) for i in range(epub_core.MAX_TOTAL // big + 1)],
                      [self.info(str(i)) for i in range(epub_core.MAX_FILES + 1)]):
            with self.assertRaises(SystemExit): self.names(*infos)

    def test_xml(self):
        with self.assertRaises(SystemExit): epub_core.parse(b" " * (epub_core.MAX_XML + 1), "big.xhtml")
        root = epub_core.parse(b'<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/hostname">]><a>&x;</a>', "entity.xhtml")
        self.assertFalse(root.text)


class SourceIsKept(unittest.TestCase):
    def refuse(self, script, fixture, *extra):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / fixture; shutil.copy(FIX / fixture, src); before = src.read_bytes()
            code, log = run(script, src, t, "-o", src, *extra)
            self.assertNotEqual(code, 0); self.assertIn("원본을 덮어쓰지 않도록", log)
            self.assertEqual(src.read_bytes(), before)

    def test_epub(self): self.refuse(EPUB / "epub_build.py", "small-garden.epub", "--lang", "ko")

    @unittest.skipUnless(has("pdfplumber", "PIL"), "needs pdfplumber and Pillow")
    def test_pdf(self): self.refuse(PDF / "build.py", "seaborn-joss.pdf", "--lang", "ko")


class Sandbox(unittest.TestCase):
    def test_no_script_disables_it_silently(self):
        for f in PDF.glob("*.py"): self.assertNotIn("no-sandbox", f.read_text(encoding="utf-8"), f.name)
        self.assertIn("chromium_sandbox=not a.allow_unsandboxed", (PDF / "build.py").read_text(encoding="utf-8"))


class Network(unittest.TestCase):
    @unittest.skipUnless(has("pdfplumber", "PIL", "playwright") and shutil.which("pdftoppm"), "needs Playwright, pdfplumber, Pillow and Poppler")
    def test_document_cannot_connect(self):
        seen = []
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self): seen.append(self.path); self.send_error(404)
            def log_message(self, *a): pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        at = f"127.0.0.1:{server.server_port}"
        block = (f'html|<img src="http://{at}/img"><iframe src="http://{at}/frame"></iframe><script>fetch("http://{at}/fetch").catch(()=>0);'
                 f'new WebSocket("ws://{at}/ws")</script><img src="data:," onerror="new WebSocket(\'ws://{at}/handler\')">')
        with tempfile.TemporaryDirectory() as t:
            work, out = Path(t) / "work", Path(t) / "out.pdf"; shutil.copytree(ROOT / "tests/cases/pdf-seaborn-ko", work)
            content = work / "content.txt"; text = content.read_text(encoding="utf-8")
            content.write_text(re.sub(r"^p\[", lambda m: block + "\np[", text, count=1, flags=re.M), encoding="utf-8")
            code, log = run(PDF / "build.py", FIX / "seaborn-joss.pdf", work, "-o", out)
            self.assertIn(at, (work / "_out.html").read_text(encoding="utf-8"))
        server.shutdown(); server.server_close()
        self.assertNotIn("대체 조판", log, "Chromium did not start, so nothing was tested")
        self.assertEqual(code, 0, log[-1500:]); self.assertEqual(seen, [])


class Fallback(unittest.TestCase):
    """Hosts without a Chromium sandbox land here, so it has to finish a document with citation links between pages."""
    @unittest.skipUnless(has("pdfplumber", "PIL", "fitz", "matplotlib") and shutil.which("pdftoppm"), "needs PyMuPDF, matplotlib and Poppler")
    def test_builds_whole_paper(self):
        with tempfile.TemporaryDirectory() as t:
            work, out = Path(t) / "work", Path(t) / "out.pdf"; shutil.copytree(ROOT / "tests/cases/pdf-seaborn-ko", work)
            code, log = run(PDF / "build.py", FIX / "seaborn-joss.pdf", work, "-o", out, "--fallback")
            self.assertEqual(code, 0, log[-1500:]); self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
