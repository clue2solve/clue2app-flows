#!/usr/bin/env python3
"""Remove shell echo from a flow's recorded_output.

Some recordings capture the shell echoing each command and showrun's exit-code marker
(`printf '\\n__SR_<token>_<n>_%d__\\n' "$?"`). This drops those marker lines and a leading
line that is just the step's own command, then writes the flow back.

    python tools/strip_echo.py 01-first-deploy/flow.yaml [...]
"""
import re
import sys
from pathlib import Path

import yaml

from showrun.record import dump_yaml

MARKER = re.compile(r"__SR_[0-9a-f]+_\d+_")


def clean(text: str, run: str) -> str:
    lines = [ln for ln in text.split("\n") if not MARKER.search(ln) and not ln.startswith("[notice] ")]
    cmds = {ln.strip() for ln in (run or "").strip().split("\n") if ln.strip()}
    while lines and lines[0].strip() in cmds:
        lines.pop(0)
    out = "\n".join(lines).strip("\n")
    return out + "\n" if out else ""


def main() -> int:
    for path in sys.argv[1:]:
        p = Path(path)
        data = yaml.safe_load(p.read_text())
        changed = 0
        for step in data.get("steps", []):
            ro = step.get("recorded_output")
            if isinstance(ro, str):
                new = clean(ro, step.get("run", ""))
                if new != ro:
                    step["recorded_output"] = new
                    changed += 1
        lines = p.read_text().splitlines()
        header = []
        for ln in lines:
            if ln.startswith("#") or (header and not ln.strip()):
                header.append(ln)
            else:
                break
        body = dump_yaml(data)
        body = "\n".join(header).rstrip() + "\n\n" + body if header else body
        p.write_text(body)
        print(f"{path}: cleaned {changed} step(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
