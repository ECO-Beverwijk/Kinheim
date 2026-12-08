# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
"""
Builds the energy-adapters website.

    pip install markdown build
    python3 site/build.py [OUT_DIR]  # after: python3 nodered/build.py; default OUT_DIR: _site

In Kinheim the root Pages workflow runs it with OUT_DIR=_site/energy-adapters, so the
site lives at https://eco-beverwijk.github.io/kinheim/energy-adapters/. All links are
relative, so the site works under any path.

The site stands on its own: visitors never need access to the repository.

  _site/index.html                  the explainer (site/index.html)
  _site/nodered/<adapter>.json      Node-RED downloads (not all-adapters.json:
  _site/nodered/composer.html       that one holds the ECO-Kinheim site tabs)
  _site/esphome/energy-adapters-esphome.zip   adapters/, packages/, examples/, secrets example
  _site/python/energy-adapters-python.zip     wheel + config examples + systemd/Docker files
  _site/docs/...html                the user READMEs, rendered

Links inside the rendered READMEs are rewritten: to another rendered page,
to a download on the site, or (for repository-only files) to plain text.
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "_site"

# User-facing READMEs that become pages on the site.
PAGES = [
    "nodered/README.md",
    *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "nodered/adapters").glob("*/README.md")),
    "esphome/FLASHING.md",
    *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "esphome/docs").glob("*/README.md")),
    "python/README.md",
    *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "python/docs").glob("*/README.md")),
]

ESPHOME_ZIP = "esphome/energy-adapters-esphome.zip"
PYTHON_ZIP = "python/energy-adapters-python.zip"

TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Energy adapters</title>
<style>
 :root{{--ink:#1f2328;--quiet:#59636e;--line:#d1d9e0;--accent:#0969da;--bg:#f6f8fa}}
 body{{font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);margin:0}}
 nav{{background:var(--bg);border-bottom:1px solid var(--line);padding:12px 20px;font-size:.95rem}}
 nav a{{margin-right:16px}} main{{max-width:860px;margin:0 auto;padding:16px 20px 64px}}
 h1{{font-size:1.8rem}} h2{{margin-top:36px;padding-bottom:4px;border-bottom:1px solid var(--line)}}
 a{{color:var(--accent)}} table{{border-collapse:collapse;width:100%;margin:12px 0;font-size:.95rem;display:block;overflow-x:auto}}
 th,td{{text-align:left;padding:8px;border:1px solid var(--line);vertical-align:top}} th{{background:var(--bg)}}
 code{{background:var(--bg);padding:1px 5px;border-radius:4px;font-size:.9em}}
 pre{{background:var(--bg);padding:12px 14px;border-radius:8px;overflow-x:auto;font-size:.88rem;line-height:1.45}} pre code{{padding:0;background:none}}
 blockquote{{margin:12px 0;padding:8px 16px;border-left:4px solid var(--accent);background:#ddf4ff55}}
</style></head><body>
<nav><a href="{root}index.html"><b>Energy adapters</b></a><a href="{root}docs/nodered/README.html">Node-RED</a><a href="{root}docs/esphome/FLASHING.html">ESP32</a><a href="{root}docs/python/README.html">Python</a></nav>
<main>{body}</main></body></html>
"""


def page_path(src: str) -> str:
    """nodered/README.md -> docs/nodered/README.html"""
    return "docs/" + src[:-3] + ".html"


def rewrite_link(src: str, target: str, text: str) -> str | None:
    """New URL for a link in a rendered README (relative to the page), or None for plain text."""
    if re.match(r"^(https?:|mailto:|#)", target):
        return target
    path, _, anchor = target.partition("#")
    resolved = (ROOT / src).parent.joinpath(path).resolve()
    try:
        rel = str(resolved.relative_to(ROOT))
    except ValueError:
        return None
    depth = page_path(src).count("/")
    up = "../" * depth
    if rel in PAGES:
        return up + page_path(rel) + (f"#{anchor}" if anchor else "")
    if rel.startswith("nodered/dist/") and rel.endswith((".json", ".html")) and "all-adapters" not in rel:
        return up + "nodered/" + Path(rel).name
    if rel.startswith(("esphome/adapters", "esphome/packages", "esphome/examples", "esphome/secrets")):
        return up + ESPHOME_ZIP
    if rel.startswith(("python/config", "python/deploy")):
        return up + PYTHON_ZIP
    return None  # repository-only (DOCUMENTATION.md, source code, ...): keep the text, drop the link


def render(src: str) -> None:
    text = (ROOT / src).read_text(encoding="utf-8")

    def link(m: re.Match) -> str:
        label, target = m.group(1), m.group(2)
        new = rewrite_link(src, target, label)
        return f"[{label}]({new})" if new else label

    text = re.sub(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "toc"])
    title = re.search(r"^# (.+)$", text, re.M)
    depth = page_path(src).count("/")
    out = OUT / page_path(src)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(TEMPLATE.format(title=html.escape(title.group(1) if title else src), body=body,
                                   root="../" * depth), encoding="utf-8")


def zip_dir(zf: zipfile.ZipFile, folder: Path, arc_root: str) -> None:
    for f in sorted(folder.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts and f.name != "secrets.yaml":
            zf.write(f, f"{arc_root}/{f.relative_to(folder)}")


def build_esphome_zip() -> None:
    target = OUT / ESPHOME_ZIP
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for sub in ("adapters", "packages", "examples"):
            zip_dir(zf, ROOT / "esphome" / sub, f"energy-adapters/{sub}")
        zf.write(ROOT / "esphome/secrets.yaml.example", "energy-adapters/secrets.yaml.example")


def build_python_zip() -> None:
    dist = OUT / "_wheel"
    subprocess.run([sys.executable, "-m", "build", "--wheel", "--outdir", str(dist), str(ROOT / "python")],
                   check=True, capture_output=True)
    wheel = next(dist.glob("*.whl"))
    target = OUT / PYTHON_ZIP
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(wheel, f"energy-adapters/{wheel.name}")
        zip_dir(zf, ROOT / "python/config", "energy-adapters/config")
        zip_dir(zf, ROOT / "python/deploy", "energy-adapters/deploy")
    shutil.rmtree(dist)


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "nodered").mkdir(parents=True)
    shutil.copy(ROOT / "site/index.html", OUT / "index.html")
    for f in (ROOT / "nodered/dist").iterdir():
        if f.suffix in (".json", ".html") and "all-adapters" not in f.name:
            shutil.copy(f, OUT / "nodered" / f.name)
    for src in PAGES:
        render(src)
    build_esphome_zip()
    build_python_zip()
    print(f"built {OUT}: " + ", ".join(
        str(p.relative_to(OUT)) for p in sorted(OUT.rglob("*")) if p.is_file() and p.suffix in (".zip",)))


if __name__ == "__main__":
    main()
