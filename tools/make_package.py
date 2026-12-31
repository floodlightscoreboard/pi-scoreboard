#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Build pi-scoreboard.zip: the package for a new board, and the update file for
existing ones (the Update page never touches an existing config.yaml).

    python3 tools/make_package.py [out_dir]
    python3 tools/make_package.py --release [out_dir]   # pi-scoreboard-<version>.zip and SHA256SUMS,
                                                        # the two files a GitHub release carries

- config.yaml in the zip is config.starter.yaml (no teams, place or accounts);
  your own config.yaml is left out.
- Left out too: data/, your logos and GIFs, test output, backups.
- If a file called .private-words exists (one word or phrase per line: your FPL
  ID, town, surname..., optionally after a label, e.g. "town: Ambridge"), the build
  stops if any of them appear in the package.
"""
import hashlib
import io
import os
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFIX = "pi-scoreboard/"
KEEP_README = ("gifs/", "logos/override/")
SKIP_PREFIX = (".github/", "premium/", "docs/", "data/", "dist/", "tests/out", "tests/golden/", "tests/recordings/", "tests/behaviour/", ".git/")
SKIP_NAMES = {"config.yaml", ".private-words",
              "tools/alert_trial.py", "tests/webpush_test.py"}          # (a trial, run on its own: not for owners)
TEXT = (".py", ".yaml", ".yml", ".md", ".txt", ".sh", ".html", ".json")


def files():
    try:
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.split("\n")
        names = sorted(n for n in out if n)
    except (OSError, subprocess.CalledProcessError):
        names = []
        for d, dirs, fs in os.walk(ROOT):
            dirs[:] = [x for x in dirs if x not in (".git", "__pycache__")]
            for f in fs:
                names.append(os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/"))
    keep = []
    for n in names:
        if n in SKIP_NAMES or n.startswith(SKIP_PREFIX) or "__pycache__" in n or n.endswith((".pyc", ".bak")):
            continue
        if n.startswith(KEEP_README) and not n.endswith("README.txt"):
            continue
        if not os.path.isfile(os.path.join(ROOT, n)):
            continue
        keep.append(n)
    return keep


def _word(line: str) -> str:
    """One line of .private-words: "surname: Smith" (a label, then the word) or just "Smith"."""
    line = line.strip()
    if ":" in line:
        label, _, value = line.partition(":")
        if value.strip() and len(label) <= 20:
            line = value
    return line.strip()


def private_words():
    p = os.path.join(ROOT, ".private-words")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [_word(w).lower() for w in f if _word(w) and not w.startswith("#")]


def main():
    args = [a for a in sys.argv[1:] if a != "--release"]
    as_release = "--release" in sys.argv[1:]
    out_dir = args[0] if args else os.path.join(ROOT, "dist")
    os.makedirs(out_dir, exist_ok=True)
    sys.path.insert(0, ROOT)
    import yaml
    starter_path = os.path.join(ROOT, "config.starter.yaml")
    starter = open(starter_path, encoding="utf-8").read()
    data = yaml.safe_load(starter) or {}
    if data.get("setupDone") is not False or not data.get("configVersion"):
        sys.exit("config.starter.yaml should have setupDone: false and a configVersion")
    if (data.get("sportsDefaults") or {}).get("favoriteTeams"):
        sys.exit("config.starter.yaml shouldn't have favourite teams in it")

    words = private_words()
    problems = []
    buf = io.BytesIO()
    names = files()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            with open(os.path.join(ROOT, n), "rb") as f:
                raw = f.read()
            if n.endswith(TEXT) and words:
                low = raw.decode("utf-8", "replace").lower()
                problems += ["%s: %r" % (n, w) for w in words if w in low]
            z.writestr(PREFIX + n, raw)
        z.writestr(PREFIX + "config.yaml", starter)
        # the code this version has, so start-up can take out old files an update left behind (tidycode.py)
        z.writestr(PREFIX + "CODEFILES", "# the code files in this version (scoreboard/tidycode.py)\n"
                   + "".join(n + "\n" for n in names if n.startswith("scoreboard/") and n.endswith(".py")))
        if words:
            low = starter.lower()
            problems += ["config.yaml: %r" % w for w in words if w in low]
    if problems:
        sys.exit("Private details found, package not written:\n  " + "\n  ".join(problems))
    version = open(os.path.join(ROOT, "VERSION")).read().strip()
    name = "pi-scoreboard-%s.zip" % version if as_release else "pi-scoreboard.zip"
    path = os.path.join(out_dir, name)
    with open(path, "wb") as f:
        f.write(buf.getvalue())
    if as_release:
        with open(os.path.join(out_dir, "SHA256SUMS"), "w", encoding="utf-8") as f:
            f.write("%s  %s\n" % (hashlib.sha256(buf.getvalue()).hexdigest(), name))
    print("Wrote %s: version %s, %d files, %.1f MB%s" % (
        path, version, len(names) + 2, len(buf.getvalue()) / 1e6,
        "" if words else " (no .private-words file, so no privacy check)"))


if __name__ == "__main__":
    main()
