"""Machine-readable results for flow runs: JUnit XML per flow and one run.json per run.

`run-sandbox-tests.sh --results <dir>` uses this in place of `showrun check`. It runs a flow
the same way `showrun check` does (requires, setup, steps, verify, cleanup; stop at the first
failing step with -x) and prints the same rehearsal table, then writes:

  <dir>/<flow>.xml        one <testsuite> per flow, one <testcase> per visible step; hidden steps,
                          setup commands and `requires` are testcases in "<flow>.setup", verify
                          steps in "<flow>.verify"
  <dir>/<flow>.json       the same per flow, merged into run.json by `results.py summary`
  <dir>/run.json          run metadata and every flow (written by the summary subcommand)

Each step records: title, command, exit code, duration, expect_output, the problems found and
the last 40 lines of output. Every text field (the console table included) is scrubbed: the
flow's own `settings.redact` rules, then each -v value (except the sandbox project's name) and
each secret environment value (tokens, passwords, POSTGRES_*, C2A_FLOW_*) replaced by {{name}},
then private keys and bearer tokens, then tools/capture.py's rules, and last anything
tools/scrub-check.sh would still object to. Test case names come from the flow's default vars.

  python tools/results.py run <flow.yaml> --flow-id 01-first-deploy --out out/ [-x] [-v k=v ...]
  python tools/results.py summary --out out/ --project <p> --started <iso> [--skip id=reason ...]

Run it with the Python that has showrun installed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from capture import scrub  # noqa: E402  (same rules as recordings)

import showrun  # noqa: E402
from showrun.check import CheckResult, report  # noqa: E402
from showrun.engine import keep_requested, redact, run_step, strip_ansi, unmet_requirements  # noqa: E402
from showrun.model import DemoError, load_demo  # noqa: E402
from showrun.shell import Shell, ShellError  # noqa: E402
from rich.console import Console  # noqa: E402

TAIL_LINES = 40

# tools/scrub-check.sh's patterns, in Python syntax. Anything scrub() left that still matches
# one of these is masked, so scrub-check passes on the results.
GATE = [
    r"eyJ[A-Za-z0-9_-]{16,}",
    r"cli-login\?code=",
    r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}",
    r"\b(sk|gsk|rk)[-_][A-Za-z0-9_-]{16,}|AKIA[A-Z0-9]{16}|c2a-support-[A-Za-z0-9]{16,}",
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}",
    r"(?<![0-9.])[0-9]{12}(?![0-9.])",
    r"(?<![0-9])[0-9]{13}-",
    r"arn:aws",
    r"dkr\.ecr\.",
    r"(postgres(ql)?|mysql|mongodb|redis)://[^<\s]",
    r"(password|passwd)[\"']?\s*[:=]\s*[\"'][^\"'<$]",
    r"\.control\.apps\.clue2\.app|llm-gateway\.|\.svc\.cluster\.local|coordinator\.|\.rds\.amazonaws\.com",
    r"(?<![0-9.])(10\.[0-9]+\.[0-9]+\.[0-9]+|192\.168\.[0-9]+\.[0-9]+|172\.(1[6-9]|2[0-9]|3[01])\.[0-9]+\.[0-9]+)",
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    r"/Users/|/var/folders/",
    r"kpack|[Pp]aketo|ksvc|[Kk]native|service-binding Secret|C2A_SYSTEM_ENV|showrun-samples",
]
_GATE = [re.compile(p) for p in GATE]


# Rules neither capture.py nor scrub-check has.
EXTRA = [
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S),
     "<private-key>"),
    (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]{8,}"), r"\1<redacted>"),
]

# Environment variables whose values are always masked by exact match: the run's credentials
# and the inputs of 03/05 (a private repo, a database), whatever their shape.
SECRET_ENV = re.compile(r"TOKEN|PASSWORD|PASSWD|SECRET|_KEY$|^POSTGRES_|^C2A_FLOW_")
MIN_EXACT = 5

# Set by set_context() for the flow being run.
_CTX: Dict = {"settings": None, "exact": {}}


def set_context(settings=None, overrides: Optional[Dict[str, str]] = None) -> None:
    """Exact values to mask: every -v value except the sandbox project's name (shown as run
    metadata), and the secret environment values. Each becomes {{name}}."""
    exact: Dict[str, str] = {}
    for name, value in os.environ.items():
        if SECRET_ENV.search(name) and value and len(value) >= MIN_EXACT:
            exact[value] = "env:" + name
    for name, value in (overrides or {}).items():
        if name != "project" and value and len(value) >= MIN_EXACT:
            exact.setdefault(value, name)
    _CTX["settings"], _CTX["exact"] = settings, exact


def clean(text: Optional[str]) -> str:
    """Scrub text for publication: the flow's own `settings.redact` rules (as `showrun check`
    applies them), exact var and secret values, private keys and bearer tokens, capture.py's
    rules, and last whatever scrub-check.sh would still flag."""
    if not text:
        return ""
    out = str(text)
    if _CTX["settings"] is not None:
        out = redact(out, _CTX["settings"])
    for value, name in sorted(_CTX["exact"].items(), key=lambda kv: -len(kv[0])):
        out = out.replace(value, "{{" + name + "}}")
    for pat, rep in EXTRA:
        out = pat.sub(rep, out)
    out = scrub(out, {}).rstrip("\n")
    for pat in _GATE:
        out = pat.sub("<scrubbed>", out)
    return out


def tail(output: str, n: int = TAIL_LINES) -> str:
    """The last *n* lines, scrubbed as a whole first so a multi-line secret is caught."""
    text = strip_ansi(output or "").replace("\r\n", "\n").replace("\r", "")
    return "\n".join(clean(text).splitlines()[-n:])


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git_blob_sha(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()[:10]


def git_commit_sha(path: Path) -> str:
    try:
        r = subprocess.run(["git", "-C", str(path.parent), "log", "-1", "--format=%H", "--", path.name],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip()[:10]
    except Exception:
        return ""


def tool_version(cmd: List[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        line = (r.stdout or r.stderr).strip().splitlines()
        return clean(line[0]) if line else ""
    except Exception:
        return ""


# ---------------------------------------------------------------- running a flow
def step_record(kind: str, n: int, title: str, command: str, status: str, *, exit_code=None,
                duration: float = 0.0, expect_output: Optional[str] = None, expect_exit=None,
                problems: Optional[List[str]] = None, output: str = "", attempts: int = 1) -> Dict:
    return {
        "kind": kind,                     # step | hidden | setup | requires | verify
        "n": n,
        "title": clean(title),
        "command": clean(command),
        "status": status,                 # pass | fail | skip
        "exit_code": exit_code,
        "expect_exit": expect_exit,
        "expect_output": clean(expect_output) or None,
        "attempts": attempts,
        "duration": round(duration, 3),
        "problems": [clean(p) for p in (problems or [])],
        "output_tail": tail(output),
    }


def run_flow(flow: Path, flow_id: str, overrides: Dict[str, str], stop_on_fail: bool,
             keep: bool = False) -> Dict:
    started, t0 = now(), time.monotonic()
    rec: Dict = {
        "id": flow_id, "file": flow.name, "file_commit": git_commit_sha(flow),
        "file_blob": git_blob_sha(flow), "started": started, "steps": [], "cleanup": [],
    }
    try:
        demo = load_demo(flow, overrides)
        set_context(demo.settings, overrides)
    except DemoError as e:
        set_context(None, overrides)
        rec["steps"].append(step_record("requires", 0, "load flow", "", "fail", problems=[str(e)]))
        return finish(rec, t0)
    rec["title"] = clean(demo.title or flow_id)
    # Test case names come from the flow with its default vars, so a step's name stays the same
    # from run to run (each run uses new app names); the command keeps this run's values.
    try:
        tmpl = load_demo(flow, {})
    except DemoError:
        tmpl = demo
    if len(tmpl.steps) != len(demo.steps) or len(tmpl.setup) != len(demo.setup) \
            or len(tmpl.verify) != len(demo.verify):
        tmpl = demo

    def first_line(cmd: str) -> str:
        return cmd.strip().splitlines()[0] if cmd.strip() else cmd
    s = demo.settings
    stop_on_fail = stop_on_fail or s.stop_on_failure
    steps: List[Dict] = rec["steps"]
    sh = Shell(s.shell, cwd=s.cwd, env=s.env)
    blocked = False
    try:
        unmet = unmet_requirements(demo, sh)
        if unmet:
            blocked = True
            for msg in unmet:
                steps.append(step_record("requires", 0, "requires", "", "fail",
                                         problems=[msg + " (nothing was run)"]))
            return finish(rec, t0)
        for i, cmd in enumerate(demo.setup):
            r = sh.run(cmd, timeout=s.timeout)
            steps.append(step_record("setup", 0, "setup: " + first_line(tmpl.setup[i]), cmd,
                                     "pass" if r.exit_code == 0 else "fail", exit_code=r.exit_code,
                                     duration=r.duration, expect_exit=0, output=r.output,
                                     problems=[] if r.exit_code == 0 else [f"exit {r.exit_code}"]))
        stopped = False
        for n, step in enumerate(demo.steps, 1):
            kind = "hidden" if step.hidden else "step"
            name = tmpl.steps[n - 1].label()
            if stopped:
                if step.run or step.wait_for:
                    steps.append(step_record(kind, n, name, step.run or "", "skip",
                                             expect_output=step.expect_output,
                                             problems=["not run: an earlier step failed"]))
                continue
            if step.run and not step.execute:
                steps.append(step_record(kind, n, name, step.run, "skip",
                                         problems=["canned output (execute: false)"]))
                continue
            if not step.run and not step.wait_for:
                continue
            problems: List[str] = []
            exit_code, dur, output, attempts = None, 0.0, "", 1
            if step.run and step.background:
                sh.start_background(step.run)
            elif step.run:
                try:
                    o = run_step(sh, step, s.timeout)
                except ShellError as e:  # the shell is gone; record it and stop
                    problems = [str(e)]
                    stop_on_fail = True
                else:
                    exit_code, dur, output, attempts = o.result.exit_code, o.result.duration, o.result.output, o.attempts
                    problems = list(o.problems)
            if step.wait_for and not sh.wait_for(step.wait_for, step.wait_timeout):
                problems.append(f"wait_for failed: {step.wait_for}")
            cmd = step.run or ("wait_for: " + step.wait_for if step.wait_for else "")
            steps.append(step_record(kind, n, name, cmd, "fail" if problems else "pass",
                                     exit_code=exit_code, duration=dur, expect_output=step.expect_output,
                                     expect_exit=step.expect_exit, problems=problems, output=output,
                                     attempts=attempts))
            if problems and stop_on_fail:
                stopped = True
        if not stopped:
            for v, vt in zip(demo.verify, tmpl.verify):
                o = run_step(sh, v, s.timeout)
                steps.append(step_record("verify", 0, "verify: " + vt.label(), v.run or "",
                                         "fail" if o.problems else "pass", exit_code=o.result.exit_code,
                                         duration=o.result.duration, expect_output=v.expect_output,
                                         expect_exit=v.expect_exit, problems=o.problems,
                                         output=o.result.output, attempts=o.attempts))
    finally:
        if not (blocked or keep_requested(keep)):
            for cmd in demo.cleanup:
                try:
                    r = sh.run(cmd, timeout=max(30, s.timeout or 0))
                    rec["cleanup"].append({"command": clean(cmd), "exit_code": r.exit_code,
                                           "output_tail": tail(r.output, 10)})
                except Exception as e:  # cleanup must never hide the result
                    rec["cleanup"].append({"command": clean(cmd), "exit_code": None, "error": clean(str(e))})
        try:
            sh.close()
        except Exception:
            pass
    return finish(rec, t0)


def finish(rec: Dict, t0: float) -> Dict:
    rec["ended"] = now()
    rec["duration"] = round(time.monotonic() - t0, 3)
    fails = [x for x in rec["steps"] if x["status"] == "fail"]
    rec["status"] = "fail" if fails else "pass"
    return rec


def print_table(rec: Dict) -> bool:
    """The same table `showrun check` prints."""
    rows = []
    for x in rec["steps"]:
        if x["kind"] == "setup" and x["status"] != "fail":
            continue
        detail = list(x["problems"])
        if x["status"] == "fail" and x["output_tail"]:
            detail.append("… " + " | ".join(x["output_tail"].splitlines()[-3:]))
        rows.append(CheckResult(x["n"], x["title"] + (f" (attempt {x['attempts']})" if x["attempts"] > 1 else ""),
                                {"pass": "ok", "fail": "fail", "skip": "skip"}[x["status"]],
                                "; ".join(detail), x["duration"]))
    return report(rows, Console())


# ---------------------------------------------------------------- JUnit
# The user-facing part of the platform each flow checks. The results page's status view groups
# checks by this, so keep the names in step with its component list (int-tests-ui
# api/latest_status.py). A flow not listed here, and 99-cleanup, count as "other".
FLOW_COMPONENTS = {
    "01-first-deploy": "onboarding",
    "02-day2-ops": "deploys",
    "03-private-repo": "deploys",
    "04-daari-llm": "llm-gateway",
    "05-daari-postgres": "databases",
    "06-daari-llm-byo": "llm-gateway",
    "07-domains": "deploys",
    "08-mcp": "mcp",
}
_COMPONENT_RE = re.compile(r"^[a-z][a-z0-9-]{0,39}$")


def flow_component(flow_id: str) -> str:
    comp = FLOW_COMPONENTS.get(flow_id, "other")
    return comp if _COMPONENT_RE.match(comp) else "other"


def junit_suite(rec: Dict, meta: Dict) -> ET.Element:
    cases = rec["steps"]
    suite = ET.Element("testsuite", {
        "name": rec["id"],
        "tests": str(len(cases)),
        "failures": str(sum(c["status"] == "fail" for c in cases)),
        "errors": "0",
        "skipped": str(sum(c["status"] == "skip" for c in cases)),
        "time": f"{rec.get('duration', 0):.3f}",
        "timestamp": rec["started"].rstrip("Z"),
        "hostname": meta.get("runner_host", ""),
    })
    component = flow_component(rec["id"])
    props = ET.SubElement(suite, "properties")
    for k, v in (("flow_title", rec.get("title", "")), ("flow_file", rec["file"]),
                 ("flow_file_commit", rec["file_commit"]), ("flow_file_blob", rec["file_blob"]),
                 ("project", meta.get("project", "")), ("c2a_version", meta.get("c2a_version", "")),
                 ("showrun_version", meta.get("showrun_version", ""))):
        ET.SubElement(props, "property", {"name": k, "value": str(v)})
    for c in cases:
        group = {"step": "", "hidden": ".setup", "setup": ".setup", "requires": ".setup",
                 "verify": ".verify"}[c["kind"]]
        name = (f"{c['n']:02d} " if c["n"] else "") + c["title"]
        tc = ET.SubElement(suite, "testcase", {"classname": rec["id"] + group, "name": name,
                                               "time": f"{c['duration']:.3f}"})
        tc_props = ET.SubElement(tc, "properties")
        ET.SubElement(tc_props, "property", {"name": "component", "value": component})
        body = "\n".join(filter(None, [
            f"command: {c['command']}" if c["command"] else "",
            f"exit code: {c['exit_code']}" + (f" (expected {c['expect_exit']})" if c["expect_exit"] is not None else "")
            if c["exit_code"] is not None else "",
            f"expect_output: /{c['expect_output']}/" if c["expect_output"] else "",
            f"attempts: {c['attempts']}" if c["attempts"] > 1 else "",
            f"--- last {TAIL_LINES} lines of output ---\n{c['output_tail']}" if c["output_tail"] else "",
        ]))
        if c["status"] == "fail":
            f = ET.SubElement(tc, "failure", {"message": "; ".join(c["problems"]) or "failed",
                                              "type": "StepFailed"})
            f.text = body
        elif c["status"] == "skip":
            ET.SubElement(tc, "skipped", {"message": "; ".join(c["problems"])})
        if body and c["status"] != "fail":
            ET.SubElement(tc, "system-out").text = body
    return suite


def write_xml(el: ET.Element, path: Path) -> None:
    ET.indent(el)
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(el, encoding="unicode") + "\n")


def runner_host() -> str:
    """Not the raw host name, which is often a personal machine's: GitHub Actions runs say so,
    anything else is a short hash of the name (enough to tell runners apart)."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return "github-actions"
    return "host-" + hashlib.sha256(socket.gethostname().encode()).hexdigest()[:10]


def run_meta(project: str) -> Dict:
    return {
        "project": clean(project),
        "c2a_version": tool_version(["c2a", "--version"]),
        "showrun_version": showrun.__version__,
        "runner_host": runner_host(),
    }


# ---------------------------------------------------------------- commands
def cmd_run(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    overrides = dict(v.split("=", 1) for v in a.var)
    set_context(None, overrides)
    meta = run_meta(overrides.get("project", ""))
    rec = run_flow(Path(a.flow), a.flow_id, overrides, a.fail_fast)
    rec["vars"] = sorted(overrides)  # names only; values are masked everywhere
    print_table(rec)
    (out / f"{a.flow_id}.json").write_text(json.dumps({"meta": meta, "flow": rec}, indent=2) + "\n")
    write_xml(junit_suite(rec, meta), out / f"{a.flow_id}.xml")
    return 0 if rec["status"] == "pass" else 1


def cmd_summary(a) -> int:
    set_context(None, None)
    out = Path(a.out)
    flows, meta = [], run_meta(a.project)
    for p in sorted(out.glob("*.json")):
        if p.name == "run.json":
            continue
        data = json.loads(p.read_text())
        flows.append(data["flow"])
        meta = data.get("meta", meta)
    for s in a.skip:
        fid, _, reason = s.partition("=")
        flows.append({"id": fid, "status": "skip", "reason": clean(reason), "steps": []})
    flows.sort(key=lambda f: f["id"])
    counts = {k: sum(f["status"] == k for f in flows) for k in ("pass", "fail", "skip")}
    run = {
        "run": {**meta, "suffix": clean(a.suffix or ""), "started": a.started, "ended": now(),
                "status": "fail" if counts["fail"] else "pass", "counts": counts},
        "flows": flows,
    }
    (out / "run.json").write_text(json.dumps(run, indent=2) + "\n")
    return 0


def cmd_cleanup(a) -> int:
    """Record the runner's end-of-run check (no app from this run left behind) as one more
    flow, 99-cleanup, so it shows up in run.json and the JUnit files like any flow."""
    set_context(None, None)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta, t0 = run_meta(a.project), time.monotonic()
    rec: Dict = {"id": "99-cleanup", "file": "", "file_commit": "", "file_blob": "",
                 "started": now(), "title": "Nothing left behind", "cleanup": [],
                 "steps": [step_record("verify", 1, "no app from this run is left in the project",
                                       "c2a apps list", a.status,
                                       problems=[a.detail] if a.detail else [])]}
    finish(rec, t0)
    (out / "99-cleanup.json").write_text(json.dumps({"meta": meta, "flow": rec}, indent=2) + "\n")
    write_xml(junit_suite(rec, meta), out / "99-cleanup.xml")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run one flow and write <out>/<flow-id>.xml and .json")
    r.add_argument("flow")
    r.add_argument("--flow-id", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("-x", "--fail-fast", action="store_true", help="stop at the first failing step")
    r.add_argument("-v", "--var", action="append", default=[], help="name=value (like showrun -v)")
    c = sub.add_parser("cleanup", help="write <out>/99-cleanup.xml and .json for the end-of-run check")
    c.add_argument("--out", required=True)
    c.add_argument("--project", default="")
    c.add_argument("--status", choices=("pass", "fail"), required=True)
    c.add_argument("--detail", default="")
    s = sub.add_parser("summary", help="merge <out>/*.json into <out>/run.json")
    s.add_argument("--out", required=True)
    s.add_argument("--project", default="")
    s.add_argument("--suffix", default="")
    s.add_argument("--started", required=True)
    s.add_argument("--skip", action="append", default=[], help="flow-id=reason for flows not run")
    a = ap.parse_args(argv)
    return {"run": cmd_run, "cleanup": cmd_cleanup, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
