#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Every check in one command (audit P0.5): all the test scripts, the page checks, the
package check and the golden pictures - on this computer's Python and, with --pi, on a
copy of the Pi's software too (Python 3.9, Pillow 8.1.2, PyYAML 5.3.1, requests 2.25.1).

    python3 tests/run_all.py                  # everything, on this Python
    python3 tests/run_all.py --pi             # ...and again on the Pi stack (golden pictures there)
    python3 tests/run_all.py --setup-pi       # build the Pi stack first (needs uv), then as --pi
    python3 tests/run_all.py --quick          # skip the golden pictures (a minute instead of ten)
    python3 tests/run_all.py results tvsync   # only scripts whose names contain these words
    python3 tests/run_all.py --free           # as the free board: the premium pack switched off

With the premium pack installed (premium/), its own checks (premium/tests) run too, and the golden
pictures are the pack's set; `--both` runs everything with the pack and then again as the free board.

New *_test.py scripts are picked up by themselves. A script that fails is run once more on
its own: if it passes then, it's reported as FLAKY (it doesn't make the run red, but say so).
A test also fails when the board's own code raises an AttributeError or a NameError that something
swallows (tests/strict; Python 3.12 or later).
The golden pictures are only checked against an approved set (tests/golden/); the update
zip doesn't include one, so make it first on the unchanged code: python3 tests/golden.py approve.
Logs: tests/out_runall/. Exit code 0 when everything passed.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOGS = os.path.join(HERE, "out_runall")
PI_PINS = os.path.join(HERE, "pi_stack.txt")
PI_HOME = os.path.join(os.path.expanduser("~"), ".cache", "pi-scoreboard", "py39")
EXTRA = ["check_pages.py", "package_check.py"]
PACK_TESTS = os.path.join(ROOT, "premium", "tests")
PACK = os.path.isdir(os.path.join(ROOT, "premium", "scoreboard"))
FREE_ENV = dict(os.environ, SCOREBOARD_NO_PREMIUM="1")


def scripts(only, pack=PACK):
    found = sorted(os.path.basename(p) for p in glob.glob(os.path.join(HERE, "*_test.py"))) + EXTRA
    if pack:
        found += sorted(os.path.join(PACK_TESTS, os.path.basename(p)) for p in glob.glob(os.path.join(PACK_TESTS, "*_test.py")))
    if only:
        found = [s for s in found if any(o in s for o in only)]
    return found


def pi_python(explicit=None):
    for p in (explicit, os.environ.get("SCOREBOARD_PI_PYTHON"), os.path.join(PI_HOME, "bin", "python")):
        if p and os.path.exists(p):
            return p
    return None


def setup_pi():
    """A Python 3.9 environment with the Pi's library versions (uv does the work)."""
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("--setup-pi needs uv (pip install uv), or point --pi at a Python 3.9 with "
                         + open(PI_PINS).read().replace("\n", " "))
    os.makedirs(os.path.dirname(PI_HOME), exist_ok=True)
    for cmd in ([uv, "python", "install", "3.9"], [uv, "venv", "-q", "--allow-existing", "-p", "3.9", PI_HOME],
                [uv, "pip", "install", "-q", "-p", os.path.join(PI_HOME, "bin", "python"), "-r", PI_PINS]):
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit("setting up the Pi stack failed: %s\n%s" % (" ".join(cmd), r.stderr[-1500:]))
    return os.path.join(PI_HOME, "bin", "python")


def stack_name(py):
    r = subprocess.run([py, "-c", "import sys, PIL; print('%d.%d.%d' % sys.version_info[:3], PIL.__version__)"],
                       capture_output=True, text=True)
    v = r.stdout.split()
    return "Python %s, Pillow %s" % (v[0], v[1]) if len(v) == 2 else py


NOWHERE = "http://127.0.0.1:9"      # a way out that never answers
# Tests that feed the code nonsense on purpose, so its mistakes are the data's: nothing hidden is looked for.
LOOSE = {"chaos_test.py": "damaged answers are the point", "review_test.py": "so are damaged files and answers here"}


def hidden(path):
    """The mistakes a test raised that something swallowed (tests/strict)."""
    try:
        with open(path, encoding="utf-8") as f:
            return ["FAIL hidden mistake: " + ln for ln in f.read().splitlines()]
    except OSError:
        return []


def run(py, script, tag, timeout=1200, env=None):
    os.makedirs(LOGS, exist_ok=True)
    log = os.path.join(LOGS, "%s.%s.log" % (os.path.basename(script)[:-3], tag))
    slip = log[:-4] + ".hidden"
    if os.path.exists(slip):
        os.unlink(slip)
    # nobody outside: a test that forgets to make its answers up gets none, here and on GitHub alike. (One asked the real
    # ESPN as it started. It passed until the day its made-up match was on, then held up a release: 27 Dec 2026)
    env = dict(env or os.environ, **{k: v for name, v in (("http_proxy", NOWHERE), ("https_proxy", NOWHERE), ("no_proxy", "127.0.0.1,localhost,::1"))
                                     for k in (name, name.upper())})
    if os.path.basename(script) not in LOOSE and script != "golden.py":
        env = dict(env, STRICT_LOG=slip)
        env["PYTHONPATH"] = os.pathsep.join([os.path.join(HERE, "strict")] + [p for p in (env.get("PYTHONPATH"),) if p])
    t0 = time.time()
    try:
        r = subprocess.run([py, os.path.join(HERE, script)], cwd=ROOT, capture_output=True, text=True,
                           timeout=timeout, env=env)
        out, ok = r.stdout + r.stderr, r.returncode == 0
    except subprocess.TimeoutExpired as e:
        out, ok = "%s\nTIMED OUT after %d s" % (e.stdout or "", timeout), False
    slips = hidden(slip)
    if slips:
        out, ok = (out if isinstance(out, str) else "") + "\n" + "\n".join(slips), False
    with open(log, "w", encoding="utf-8") as f:
        f.write(out if isinstance(out, str) else out.decode("utf-8", "replace"))
    lines = (out if isinstance(out, str) else "").splitlines()
    fails = [ln for ln in lines if ln.startswith("FAIL") or " ERROR" in ln or "Error" in ln] or lines[-3:]
    return {"script": os.path.basename(script) + (" (pack)" if script.startswith(PACK_TESTS) else ""), "ok": ok, "secs": time.time() - t0, "log": log, "fails": fails[:5]}


def run_stack(py, tag, names, jobs, env=None):
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        results = list(ex.map(lambda s: run(py, s, tag, env=env), names))
    for r, name in zip(results, names):    # a failure under load: once more on its own
        if not r["ok"]:
            again = run(py, name, tag, env=env)
            if again["ok"]:
                r.update(ok=True, flaky=True, secs=r["secs"] + again["secs"])
    return results


def golden(py, tag, strict, env=None):
    free = env is not None and env.get("SCOREBOARD_NO_PREMIUM")
    if not os.path.isdir(os.path.join(HERE if free or not PACK else PACK_TESTS, "golden")):
        return {"script": "golden pictures", "ok": not strict, "skipped": True, "secs": 0.0, "fails": [],
                "log": "no approved set: run  python3 tests/golden.py approve  on the unchanged code first"}
    r = run(py, "golden.py", tag, timeout=3600, env=env)
    r["script"] = "golden pictures"
    lines = open(r["log"], encoding="utf-8").read().strip().splitlines()
    r["summary"] = next((ln for ln in lines if "pictures checked" in ln or "Approved" in ln), lines[-1] if lines else "")
    r["fails"] = [ln.strip() for ln in lines if ln.strip().startswith(("changed", "gone", "new "))]
    return r


def report(title, results):
    print("\n%s" % title)
    bad = 0
    for r in results:
        state = "SKIP " if r.get("skipped") else "FLAKY" if r.get("flaky") else "ok   " if r["ok"] else "FAIL "
        note = r.get("summary") or (r["log"] if r.get("skipped") or not r["ok"] else "")
        print("  %s %-24s %5.0f s  %s" % (state, r["script"].replace(".py", ""), r["secs"], note))
        for f in r.get("fails") or []:
            if not r["ok"]:
                print("        " + f[:150])
        bad += 0 if r["ok"] else 1
    return bad


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("only", nargs="*", help="only scripts whose names contain these words")
    p.add_argument("--pi", nargs="?", const="", default=None, metavar="PYTHON",
                   help="also run on the Pi stack (this Python, $SCOREBOARD_PI_PYTHON or the one --setup-pi made)")
    p.add_argument("--setup-pi", action="store_true", help="build the Pi stack with uv first")
    p.add_argument("--quick", action="store_true", help="skip the golden pictures")
    p.add_argument("--strict", action="store_true", help="a missing approved picture set counts as a failure")
    p.add_argument("-j", "--jobs", type=int, default=4, help="scripts at once (default 4)")
    p.add_argument("--free", action="store_true", help="as the free board (the premium pack switched off)")
    p.add_argument("--both", action="store_true", help="with the pack, then again as the free board")
    a = p.parse_args()

    names = scripts(a.only, pack=PACK and not a.free)
    if not names:
        raise SystemExit("No test script matches %s" % " ".join(a.only))
    stacks = [(sys.executable, "here")]
    if a.setup_pi:
        a.pi = setup_pi()
    if a.pi is not None:
        py = pi_python(a.pi or None)
        if py is None:
            raise SystemExit("No Pi stack found: run with --setup-pi, or --pi /path/to/python3.9")
        stacks.append((py, "pi"))
    t0 = time.time()
    bad = 0
    modes = [(None, "with the premium pack" if PACK else "")]
    if a.free or not PACK:
        modes = [(FREE_ENV, "the free board")]
    elif a.both:
        modes.append((FREE_ENV, "the free board"))
    for env, what in modes:
        mode_names = names if env is None else scripts(a.only, pack=False)
        for i, (py, tag) in enumerate(stacks):
            t = tag if env is None else tag + ".free"
            results = run_stack(py, t, mode_names, a.jobs, env)
            last = i == len(stacks) - 1
            if not a.quick and not a.only and last:      # the pictures: once, on the Pi stack when there is one
                results.append(golden(py, t, a.strict, env))
            bad += report("%s (%s)%s: %d scripts" % ("Pi stack" if tag == "pi" else "This computer", stack_name(py),
                                                     (", " + what) if what else "", len(mode_names)), results)
    print("\n%s in %d min" % ("ALL GREEN" if not bad else "%d FAILED" % bad, round((time.time() - t0) / 60)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
