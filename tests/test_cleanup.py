"""The check for apps a run left behind (run-sandbox-tests.sh), with a stub c2a
that prints what 0.8.0 prints. It runs no flow: 06 is a preview, always skipped."""
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

C2A = """#!/bin/sh
case "$1 $2" in
  "project use") ;;
  "status ") echo "Active Project: sandbox (sandbox)";;
  "apps list") cat "$STUB/apps";;
  "app delete") echo "$3" >> "$STUB/deleted"; cp "$STUB/after" "$STUB/apps";;
esac
"""
NONE = "\N{MOBILE PHONE} No applications found\n"
ERROR = ("Error listing apps: 403 Client Error: Forbidden for url: \n"
         "https://api.example.test/api/k8s-image/?appGroupId=1\n" + NONE)


def apps(*names):
    return json.dumps([{"metadata": {"name": f"1767-{n}-image", "displayName": n},
                        "status": {"serviceReady": "True"}} for n in names])


@pytest.mark.parametrize("before, after, verdict, deleted", [
    (apps("someone-elses"), "", "PASS 99-cleanup", []),
    (NONE, "", "PASS 99-cleanup", []),
    (apps("first-t1", "my-first-t1", "first-t12"), NONE, "PASS 99-cleanup", ["first-t1"]),
    (apps("first-t1"), apps("first-t1"), "FAIL 99-cleanup (left: first-t1)", ["first-t1"]),
    (json.dumps([{"metadata": {"name": "1767-day2-t1-image"}}]), NONE, "PASS 99-cleanup", ["day2-t1"]),
    (ERROR, "", "FAIL 99-cleanup (couldn't list apps to check)", []),
    ("", "", "FAIL 99-cleanup (couldn't list apps to check)", []),
], ids=["others only", "no apps", "removed", "left", "no display name", "refused", "no answer"])
def test_an_app_left_behind_is_seen(tmp_path, before, after, verdict, deleted):
    for name, text in (("c2a", C2A), ("showrun", "#!/bin/sh\necho 0.2.0\n"), ("sleep", "#!/bin/sh\n")):
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    (tmp_path / "apps").write_text(before)
    (tmp_path / "after").write_text(after)
    env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "HOME": str(tmp_path), "STUB": str(tmp_path),
           "C2A_BIN_DIR": str(tmp_path)}
    r = subprocess.run(["bash", str(ROOT / "run-sandbox-tests.sh"), "-p", "sandbox", "-s", "t1",
                        "06-daari-llm-byo"], env=env, capture_output=True, text=True, timeout=60)
    assert verdict in r.stdout, r.stdout + r.stderr
    assert r.returncode == (0 if verdict.startswith("PASS") else 1)
    log = tmp_path / "deleted"
    assert (log.read_text().split() if log.exists() else []) == deleted
