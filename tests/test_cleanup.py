"""The check for apps a run left behind (run-sandbox-tests.sh), with a stub c2a
that prints what 0.8.0 prints. No flow really runs: the stub showrun only puts
`during` in place, the app list as it is after flow 01."""
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

STUBS = {
    "c2a": """#!/bin/sh
case "$1 $2" in
  "status ") echo "Active Project: sandbox (sandbox)";;
  "apps list") cat "$STUB/apps";;
  "app delete") echo "$3" >> "$STUB/deleted"; cp "$STUB/after" "$STUB/apps";;
esac
""",
    "showrun": """#!/bin/sh
[ "$1" = version ] && echo 0.2.0 && exit
echo ran >> "$STUB/flows"; cp "$STUB/during" "$STUB/apps"
""",
    "sleep": "#!/bin/sh\n",
}
NONE = "\N{MOBILE PHONE} No applications found\n"
ERROR = ("Error listing apps: 403 Client Error: Forbidden for url: \n"
         "https://api.example.test/api/k8s-image/?appGroupId=1\n" + NONE)


def apps(*names):
    return json.dumps([{"metadata": {"name": f"1767-{n}-image", "displayName": n},
                        "status": {"serviceReady": "True"}} for n in names])


def run(tmp_path, before, during="", after="", *flows):
    for name, text in STUBS.items():
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    for name, text in (("apps", before), ("during", during), ("after", after)):
        (tmp_path / name).write_text(text)
    env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "HOME": str(tmp_path), "STUB": str(tmp_path),
           "C2A_BIN_DIR": str(tmp_path)}
    r = subprocess.run(["bash", str(ROOT / "run-sandbox-tests.sh"), "-p", "sandbox", "-s", "t1",
                        *(flows or ["01-first-deploy"])], env=env, capture_output=True, text=True, timeout=60)
    log = tmp_path / "deleted"
    return r, log.read_text().split() if log.exists() else []


@pytest.mark.parametrize("before, during, after, verdict, deleted", [
    (apps("someone-elses"), apps("someone-elses"), "", "PASS 99-cleanup", []),
    (NONE, NONE, "", "PASS 99-cleanup", []),
    (NONE, apps("first-t1", "my-first-t1", "first-t12"), NONE, "PASS 99-cleanup", ["first-t1"]),
    (NONE, apps("first-t1"), apps("first-t1"), "FAIL 99-cleanup (left: first-t1)", ["first-t1"]),
    (NONE, json.dumps([{"metadata": {"name": "1767-first-t1-image"}}]), NONE, "PASS 99-cleanup", ["first-t1"]),
    # day2-t1 is the name of a flow that didn't run
    (apps("day2-t1"), apps("day2-t1"), "", "PASS 99-cleanup", []),
    (NONE, ERROR, "", "FAIL 99-cleanup (couldn't list apps to check)", []),
    (NONE, "", "", "FAIL 99-cleanup (couldn't list apps to check)", []),
], ids=["others only", "no apps", "removed", "left", "no display name", "another flow's name",
        "refused", "no answer"])
def test_an_app_left_behind_is_seen(tmp_path, before, during, after, verdict, deleted):
    r, gone = run(tmp_path, before, during, after)
    assert verdict in r.stdout, r.stdout + r.stderr
    assert r.returncode == (0 if verdict.startswith("PASS") else 1)
    assert gone == deleted


@pytest.mark.parametrize("before, why", [
    (apps("day2-t1"), "already has day2-t1"),
    (ERROR, "couldn't list the apps"),
    ("", "couldn't list the apps"),
], ids=["name taken", "list refused", "no answer"])
def test_a_run_does_not_start_unless_its_app_names_are_free(tmp_path, before, why):
    r, gone = run(tmp_path, before, "", "", "01-first-deploy", "02-day2-ops")
    assert r.returncode == 2 and why in r.stdout, r.stdout + r.stderr
    assert not gone and not (tmp_path / "flows").exists()
