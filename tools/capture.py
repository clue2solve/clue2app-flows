#!/usr/bin/env python3
"""Run a showrun flow live, once, and save each step's scrubbed output as `recorded_output`.

Why this exists: `showrun record` is interactive (you type the demo in a shell). These flows
are written by hand, so this script plays the role of `record` for an existing flow file:

  * checks `requires` first, then runs `setup`, every step and `cleanup` in one persistent shell,
    using showrun's own engine, so `retry`, `capture`, exit codes, `expect_output` and `wait_for`
    behave exactly as in `showrun check` (needs showrun >= 0.2),
  * scrubs every captured output (tokens, JWTs, emails, AWS account IDs, ARNs, internal
    hostnames, connection strings, the login poll URL ...) and swaps the live values of the
    flow's vars back to `{{var}}` placeholders, so the recording replays with *your* names,
  * shortens outputs longer than MAX_LINES to their first and last lines, saying how many were left out,
  * writes the result into the flow's `recorded_output` fields only if every step passed
    (use --force to save a partial recording) and the scrubbed text passes a final leak check.

Run it with the Python that has showrun installed, e.g.:

    $(head -1 "$(command -v showrun)" | cut -c3-) tools/capture.py 01-first-deploy/flow.yaml \
        -v project=showrun-demo -v app=hello-abc123
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import yaml

from showrun.engine import run_step, unmet_requirements
from showrun.model import load_demo
from showrun.player import _strip_ansi
from showrun.record import dump_yaml
from showrun.shell import Shell

# ---------------------------------------------------------------- scrubbing
# (pattern, replacement). Order matters: specific before generic.
SCRUB: List[Tuple[str, str]] = [
    (r"https?://[^\s\"']*/cli-login\?code=[^\s\"']+", "<login-url>"),
    (r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}", "<jwt>"),
    (r"eyJ[A-Za-z0-9_-]{16,}", "<jwt>"),
    (r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b", "<github-token>"),
    (r"\bc2a-support-[A-Za-z0-9_-]{6,}", "c2a-support-<token>"),
    (r"\b(sk|gsk|rk)[-_][A-Za-z0-9_-]{16,}", "<api-key>"),
    (r"\b(AKIA|ASIA)[A-Z0-9]{16}\b", "<aws-access-key>"),
    (r"\barn:aws[a-z-]*:[^\s\"',]+", "<arn>"),
    (r"\b\d{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com[^\s\"']*", "<registry>/<image>"),
    (r"\b(postgres(ql)?|mysql|mongodb(\+srv)?|redis|amqp)://[^\s\"']+", r"\1://<redacted>"),
    (r"(?i)(password|passwd|pwd|secret|token|api[_-]?key)(\"?\s*[:=]\s*\"?)(?!<)(?!\{\{)(?![^\s\"',}]*\*\*\*\*)[^\s\"',}]+", r"\1\2<redacted>"),
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "<email>"),
    (r"(?<![\d.])\d{12}(?![\d.])", "<aws-account>"),
    (r"\b\d{13}(?=-)", "<account-id>"),
    (r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "<id>"),  # account-id prefix on k8s object names
    # Internal platform hostnames. The app's own public URL (<x>.apps.clue2.app with no
    # further platform label in front) is allowed; control-plane hosts are not.
    (r"\b[a-z0-9.-]+\.control\.apps\.clue2\.app\b", "<platform-host>"),
    (r"\bllm-gateway[a-z0-9.-]*\.[a-z0-9.-]+\b", "<llm-gateway-host>"),
    (r"\b[a-z0-9.-]+\.svc(\.cluster\.local)?\b", "<cluster-host>"),
    (r"\b[a-z0-9-]+\.[a-z0-9-]+\.rds\.amazonaws\.com\b", "<db-host>"),
    (r"\b(10|172\.(1[6-9]|2\d|3[01])|192\.168)\.\d{1,3}\.\d{1,3}(\.\d{1,3})?\b", "<private-ip>"),
    (r"/Users/[^/\s]+", "~"),
    (r"(/private)?/tmp/c2a-[A-Za-z0-9._-]+", "~"),  # flows' throwaway HOME/work dirs
    (r"/private/var/folders/[^\s]+|/var/folders/[^\s]+", "<tmp>"),
]

# Final leak check: nothing matching these may survive scrubbing.
LEAKS = [
    r"eyJ[A-Za-z0-9_-]{16,}",
    r"cli-login\?code=",
    r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    r"(?<![\d.])\d{12}(?![\d.])",
    r"arn:aws",
    r"\.control\.apps\.clue2\.app",
    r"(postgres(ql)?|mysql)://(?!<redacted>)",
    r"AKIA[A-Z0-9]{16}",
    r"\b\d{13}-",
    r"dkr\.ecr\.",
]

PLACEHOLDER_MIN_LEN = 5

# Outputs longer than MAX_LINES are saved as their first and last lines (a busy app's log, for example).
MAX_LINES, HEAD_LINES, TAIL_LINES = 24, 8, 3


def scrub(text: str, placeholders: Dict[str, str]) -> str:
    text = _strip_ansi(text).replace("\r\n", "\n").replace("\r", "")
    lines = []
    for line in text.split("\n"):
        boxed = any(c in line for c in "│┃║")
        # Live values -> {{var}}, longest first so 'app-2' beats 'app'. Not inside table rows:
        # a placeholder of a different length would break the borders.
        if not boxed:
            for value, name in sorted(placeholders.items(), key=lambda kv: -len(kv[0])):
                line = line.replace(value, "{{" + name + "}}")
        for pat, rep in SCRUB:
            if not boxed:
                line = re.sub(pat, rep, line)
                continue
            # Inside a table/panel row keep each cell's width so the borders still line up:
            # pad (or trim trailing spaces of) the cell the replacement landed in.
            pos = 0
            while True:
                m = re.compile(pat).search(line, pos)
                if not m:
                    break
                new = m.expand(rep)
                if m.group(0) == new or m.end() == m.start():
                    pos = m.end() + 1
                    continue
                diff = len(m.group(0)) - len(new)
                rest = line[m.end():]
                cut = min([i for i in (rest.find(c) for c in "│┃║") if i >= 0], default=len(rest))
                cell, tail = rest[:cut], rest[cut:]
                if diff > 0:
                    cell = cell + " " * diff
                elif diff < 0:
                    trail = len(cell) - len(cell.rstrip(" "))
                    cell = cell[: len(cell) - min(-diff, max(0, trail - 1))]
                line = line[:m.start()] + new + cell + tail
                pos = m.start() + len(new)
        lines.append(line)
    text = "\n".join(lines)
    # Trailing spaces from Rich tables make noisy YAML.
    return "\n".join(line.rstrip() for line in text.split("\n")).strip("\n") + "\n"


def shorten(text: str) -> str:
    """Keep long outputs readable: the first and last lines, and how many were left out."""
    lines = text.rstrip("\n").split("\n")
    if len(lines) <= MAX_LINES:
        return text
    left_out = len(lines) - HEAD_LINES - TAIL_LINES
    return "\n".join([*lines[:HEAD_LINES], f"... ({left_out} more lines)", *lines[-TAIL_LINES:]]) + "\n"


def leaks(text: str) -> List[str]:
    return [p for p in LEAKS if re.search(p, text)]


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("flow")
    ap.add_argument("-v", "--var", action="append", default=[], help="name=value (like showrun -v)")
    ap.add_argument("--placeholder", action="append", default=None,
                    help="var names whose live values become {{name}} in recordings "
                         "(default: every var whose value is at least 5 chars)")
    ap.add_argument("--force", action="store_true", help="save even if some steps failed")
    ap.add_argument("--timeout", type=float, default=300, help="default per-step timeout")
    args = ap.parse_args()

    path = Path(args.flow)
    overrides = dict(v.split("=", 1) for v in args.var)
    demo = load_demo(path, overrides)
    text = path.read_text()
    header = []
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            header.append(line)
        else:
            break
    raw = yaml.safe_load(text)
    raw_steps = raw["steps"]

    names = args.placeholder or list(demo.vars)
    placeholders = {str(demo.vars[n]): n for n in names
                    if n in demo.vars and len(str(demo.vars[n])) >= PLACEHOLDER_MIN_LEN}

    s = demo.settings
    env = dict(s.env)
    env.setdefault("COLUMNS", "100")
    env["NO_COLOR"] = "1"  # plain-text recordings; live play keeps colour
    sh = Shell(s.shell, cwd=s.cwd, env=env, size=(int(env["COLUMNS"]), 30))
    failures: List[str] = []
    recorded: Dict[int, str] = {}
    unmet = unmet_requirements(demo, sh)
    if unmet:
        sh.close()
        for msg in unmet:
            print(f"requirement not met: {msg}", file=sys.stderr)
        print("nothing was run", file=sys.stderr)
        return 1
    try:
        for cmd in demo.setup:
            r = sh.run(cmd, timeout=s.timeout or args.timeout)
            if r.exit_code != 0:
                failures.append(f"setup `{cmd}` exited {r.exit_code}")
        for i, step in enumerate(demo.steps):
            label = f"#{i + 1} {step.label()}"
            if step.run and not step.execute:
                print(f"  skip {label} (canned)")
                continue
            if step.run and step.background:
                sh.start_background(step.run)
            elif step.run:
                outcome = run_step(sh, step, s.timeout or args.timeout)
                r = outcome.result
                out = _strip_ansi(r.output)
                problems = outcome.problems
                if problems:
                    tail = " | ".join(scrub(out, placeholders).strip().splitlines()[-4:])
                    failures.append(f"{label}: {'; '.join(problems)} … {tail}")
                    print(f"  FAIL {label}: {'; '.join(problems)}\n       … {tail}")
                else:
                    tries = f", attempt {outcome.attempts}" if outcome.attempts > 1 else ""
                    print(f"  ok   {label} ({r.duration:.1f}s{tries})")
                if not step.hidden and _strip_ansi(r.output).strip():
                    recorded[i] = shorten(scrub(r.output, placeholders))
            if step.wait_for:
                if sh.wait_for(step.wait_for, step.wait_timeout, interval=5):
                    print(f"  ok   {label} wait_for")
                else:
                    failures.append(f"{label}: wait_for gave up after {step.wait_timeout}s")
                    print(f"  FAIL {label}: wait_for gave up")
            if failures and s.stop_on_failure:
                print("  stopping: stop_on_failure is set")
                break
        else:
            for v in demo.verify:
                outcome = run_step(sh, v, s.timeout or args.timeout)
                if outcome.problems:
                    failures.append(f"verify `{v.label()}`: {'; '.join(outcome.problems)}")
                    print(f"  FAIL verify {v.label()}: {'; '.join(outcome.problems)}")
                else:
                    print(f"  ok   verify {v.label()}")
    finally:
        for cmd in demo.cleanup:
            try:
                r = sh.run(cmd, timeout=120)
                print(f"  cleanup ({r.exit_code}) {cmd[:70]}")
            except Exception as e:  # noqa: BLE001
                print(f"  cleanup error {cmd[:70]}: {e}")
        sh.close()

    bad = {i: leaks(t) for i, t in recorded.items() if leaks(t)}
    if bad:
        for i, pats in bad.items():
            print(f"LEAK in step #{i + 1}: {pats}", file=sys.stderr)
        print("not saved: scrubbed output still matches a leak pattern", file=sys.stderr)
        return 2
    if failures and not args.force:
        print(f"\n{len(failures)} failure(s); recording NOT saved (use --force):", file=sys.stderr)
        for f in failures:
            print("  - " + f, file=sys.stderr)
        return 1
    for i, out in recorded.items():
        raw_steps[i]["recorded_output"] = out
    body = dump_yaml(raw)
    # Keep the flow readable: a blank line before each titled section of steps.
    body = re.sub(r"\n(- title: )", r"\n\n\1", body.replace("\nsteps:\n\n", "\nsteps:\n"))
    body = body.replace("\nsteps:\n\n- title: ", "\nsteps:\n- title: ")
    path.write_text("\n".join(header).rstrip() + "\n\n" + body if header else body)
    print(f"saved {len(recorded)} recorded outputs to {path}"
          + (f" ({len(failures)} failures, --force)" if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
