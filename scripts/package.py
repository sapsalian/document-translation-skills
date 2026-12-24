#!/usr/bin/env python3
"""Build deterministic skill ZIPs (also copied as .skill for Claude) and a portable OpenAI plugin package."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SKILLS = ("pdf-translate", "epub-translate")

def skill_files(name):
    root = ROOT / "skills" / name
    return [(p, p.relative_to(root)) for p in sorted(root.rglob("*"))
            if p.is_file() and not p.is_symlink()
            and not any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(root).parts)
            and p.suffix != ".pyc"]

def write(name, entries):
    out = DIST / name
    with ZipFile(out, "w", compression=ZIP_DEFLATED, compresslevel=9) as z:
        for p, rel in sorted(entries, key=lambda x: str(x[1])):
            info = ZipInfo(str(rel).replace("\\", "/"), (2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = ZIP_DEFLATED
            z.writestr(info, p.read_bytes(), compresslevel=9)
    with ZipFile(out) as z:
        assert z.testzip() is None
    return f"{hashlib.sha256(out.read_bytes()).hexdigest()}  {name}"

def main():
    DIST.mkdir(exist_ok=True)
    checks = []
    plugin = [(ROOT / "platforms/openai/plugin.json", Path("plugin.json")),
              (ROOT / "LICENSE", Path("LICENSE")),
              (ROOT / "THIRD_PARTY_NOTICES.md", Path("THIRD_PARTY_NOTICES.md"))]
    for name in SKILLS:
        entries = skill_files(name)
        # License is distributed alongside original skill scripts.
        single = [(p, Path(name)/rel) for p, rel in entries]
        single.append((ROOT / "LICENSE", Path(name) / "LICENSE"))
        checks.append(write(name + ".zip", single))
        (DIST / (name + ".skill")).write_bytes((DIST / (name + ".zip")).read_bytes())   # Claude upload name
        plugin.extend((p, Path("skills") / name / rel) for p, rel in entries)
    checks.append(write("document-translation-skills-openai.zip", plugin))
    (DIST / "SHA256SUMS").write_text("\n".join(checks) + "\n", encoding="utf-8")
    print("\n".join(checks))

if __name__ == "__main__":
    main()
