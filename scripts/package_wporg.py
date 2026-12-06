#!/usr/bin/env python3
"""Build the WordPress.org edition of the ROBSE ONE theme.

The robse.jp edition and the WordPress.org edition share one source. The
WordPress.org edition leaves out what the theme review guidelines do not allow
in a theme: the one-click starter site import (demo content created from the
admin screen), the dashboard widget for those starter pages, hard-coded
Japanese admin text, and links from the admin screen to robse.jp (download
notice and the industry theme guide). Same rules as the 0.14.0 submission
(ticket #300366).

Usage: scripts/package_wporg.py OUTPUT_DIR
Creates OUTPUT_DIR/robse-one-<version>-wporg.zip and leaves the staged copy in
OUTPUT_DIR/robse-one for review.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "themes" / "robse-one"

REMOVE = [
    "assets/starter",
    "inc/corporate-setup.php",
    "inc/starter-profile.php",
    "inc/corporate-maintenance.php",
    "patterns/corporate-case-entry.php",
]

DESIGN_TEXT_JP = "Open Styles in the Site Editor and choose a design. Partner, Grid, Calm and Entry change the layout of generated starter pages as well as colors and type. Add your logo in the header and check contrast after changing colors."
DESIGN_TEXT_ORG = "Open Styles in the Site Editor and choose a design. Partner, Grid, Calm and Entry change the header, section layout and type as well as colors. Add your logo in the header and check contrast after changing colors."
DESIGN_TEXT_ORG_JA = "サイトエディターの「スタイル」でデザインを選べます。パートナー・グリッド・カーム・エントリーは、色だけでなく、ヘッダー・セクションの組み方・書体も変わります。ヘッダーにロゴを追加し、色を変えた後は読みやすさを確認してください。"

CHANGELOG_ORG = """== Changelog ==
= 0.15.1 =
* Add four style variations with their own layouts: Partner, Grid, Calm and Entry. Each one changes the header, section layout and type as well as the colors.
* Bundle Jost, Inter and Cardo (SIL Open Font License 1.1) for the new style variations.
* Break Japanese headings at natural phrase boundaries.
* Describe the new style variations in the setup screen.

= 0.14.0 =
* Include layout styles and local images for existing site pages.
* Use the block editor and the theme’s section patterns to build pages on the WordPress.org edition.

"""


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"{label}: expected one match, found {text.count(old)}")
    return text.replace(old, new)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    stage = out / "robse-one"
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(SOURCE, stage, ignore=shutil.ignore_patterns(".DS_Store", "._*", ".git", "__pycache__", "node_modules"))

    for item in REMOVE:
        path = stage / item
        if path.is_dir():
            shutil.rmtree(path)
        elif path.is_file():
            path.unlink()
        else:
            raise SystemExit(f"Missing file to remove: {item}")

    functions = stage / "functions.php"
    text = functions.read_text(encoding="utf-8")
    text = replace_once(text, "require_once get_template_directory() . '/inc/corporate-setup.php';\n\n", "", "functions.php require")
    functions.write_text(text, encoding="utf-8")

    guide = stage / "inc" / "getting-started.php"
    text = guide.read_text(encoding="utf-8")
    text = replace_once(text,
        "\t\t<?php robse_one_render_corporate_setup(); ?>\n"
        "\t\t<?php if ( ! has_action( 'robse_one_setup_extensions' ) ) : ?>\n"
        "\t\t\t<p>フォームの設定と通知確認には、<a href=\"https://robse.jp/robse-one/#download\">最新版のROBSE ONE Blocks</a>を有効化してください。</p>\n"
        "\t\t<?php endif; ?>\n", "", "getting-started.php starter setup")
    text = replace_once(text, "\t\t<?php robse_one_render_next_step(); ?>\n", "", "getting-started.php next step call")
    start = text.find("\n/**\n * 6. ")
    if start < 0 or "function robse_one_render_next_step()" not in text[start:]:
        raise SystemExit("getting-started.php: next step function not found")
    text = text[:start]
    text = replace_once(text, DESIGN_TEXT_JP, DESIGN_TEXT_ORG, "getting-started.php design text")
    guide.write_text(text, encoding="utf-8")

    lang = stage / "languages"
    pot = lang / "robse-one.pot"
    pot.write_text(replace_once(pot.read_text(encoding="utf-8"), DESIGN_TEXT_JP, DESIGN_TEXT_ORG, "pot"), encoding="utf-8")
    po = lang / "ja.po"
    text = po.read_text(encoding="utf-8")
    entry = re.search(r'msgid "' + re.escape(DESIGN_TEXT_JP) + r'"\nmsgstr "[^"\n]*"', text)
    if not entry:
        raise SystemExit("ja.po: design text entry not found")
    text = text.replace(entry.group(0), f'msgid "{DESIGN_TEXT_ORG}"\nmsgstr "{DESIGN_TEXT_ORG_JA}"')
    po.write_text(text, encoding="utf-8")
    subprocess.run(["msgfmt", "--check", "-o", str(lang / "ja.mo"), str(po)], check=True)

    readme = stage / "readme.txt"
    text = readme.read_text(encoding="utf-8")
    text = replace_once(text,
        "assets/images/corporate-workshop.webp is an AI-generated demonstration photo supplied by Robse under GPL-2.0-or-later.",
        "assets/images/corporate-hero.webp and assets/images/corporate-workshop.webp are original AI-generated photos supplied by Robse, (C) 2026 Robse, licensed GPL-2.0-or-later.",
        "readme images")
    text = replace_once(text, "License: SIL Open Font License, Version 1.1 (assets/fonts/cardo/LICENSE.txt)\nassets/", "License: SIL Open Font License, Version 1.1 (assets/fonts/cardo/LICENSE.txt)\n\nassets/", "readme fonts")
    head, sep, tail = text.partition("== Changelog ==\n")
    old = tail.find("= 0.3.0 =")
    if not sep or old < 0:
        raise SystemExit("readme.txt: changelog not found")
    text = head + CHANGELOG_ORG + tail[old:]
    readme.write_text(text, encoding="utf-8")

    for path in sorted(stage.rglob("*")):
        if path.name.startswith("._") or path.name == ".DS_Store":
            raise SystemExit(f"Unexpected file: {path}")
        if path.suffix == ".php":
            subprocess.run(["php", "-l", str(path)], check=True, capture_output=True)
    for path in sorted(stage.rglob("*")):
        if path.is_file() and path.suffix in {".php", ".html", ".json"}:
            if re.search("[぀-ヿ一-鿿]", path.read_text(encoding="utf-8")):
                raise SystemExit(f"Japanese text left in {path.relative_to(stage)}")
            if "robse.jp" in path.read_text(encoding="utf-8"):
                raise SystemExit(f"robse.jp link left in {path.relative_to(stage)}")

    version = re.search(r"^Version:\s*(\S+)", (stage / "style.css").read_text(encoding="utf-8"), re.M).group(1)
    stable = re.search(r"^Stable tag:\s*(\S+)", text, re.M).group(1)
    if version != stable:
        raise SystemExit(f"Version {version} and Stable tag {stable} differ")
    archive = out / f"robse-one-{version}-wporg.zip"
    if archive.exists():
        archive.unlink()
    env = dict(os.environ, COPYFILE_DISABLE="1")
    files = sorted(str(p.relative_to(out)) for p in stage.rglob("*"))
    subprocess.run(["zip", "-X", "-q", "-D", str(archive), *files], cwd=out, env=env, check=True)
    names = subprocess.run(["zipinfo", "-1", str(archive)], capture_output=True, text=True, check=True).stdout.split()
    bad = [n for n in names if "/._" in n or n.startswith("._") or n.endswith(".DS_Store") or not n.startswith("robse-one/")]
    if bad:
        raise SystemExit(f"Unexpected entries: {bad}")
    print(f"Created {archive} ({len(names)} files)")


if __name__ == "__main__":
    main()
