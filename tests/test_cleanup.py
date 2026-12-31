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
  "llm list") cat "$STUB/llms"; test "$(cat "$STUB/llms")" != "$(cat "$STUB/refused")";;
  "llm delete") echo "$3" >> "$STUB/deleted"; cp "$STUB/llms_after" "$STUB/llms";;
esac
""",
    "showrun": """#!/bin/sh
[ "$1" = version ] && echo 0.2.0 && exit
echo ran >> "$STUB/flows"; cp "$STUB/during" "$STUB/apps"; cp "$STUB/llms_during" "$STUB/llms"
""",
    "sleep": "#!/bin/sh\n",
}
NONE = "\N{MOBILE PHONE} No applications found\n"
ERROR = ("Error listing apps: 403 Client Error: Forbidden for url: \n"
         "https://api.example.test/api/k8s-image/?appGroupId=1\n" + NONE)


def apps(*names):
    return json.dumps([{"metadata": {"name": f"1767-{n}-image", "displayName": n},
                        "status": {"serviceReady": "True"}} for n in names])


def llms(*names):
    return json.dumps([{"metadata": {"name": f"llm-1767-{n}-binding"}, "serviceType": "llm", "name": n,
                        "k8sName": f"llm-1767-{n}-binding"} for n in names])


REFUSED = "Error listing llm instances: 403 Access denied\n"


def run(tmp_path, before, during="", after="", *flows, llm=("[]", "[]", "[]")):
    for name, text in STUBS.items():
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    for name, text in (("apps", before), ("during", during), ("after", after), ("llms", llm[0]),
                       ("llms_during", llm[1]), ("llms_after", llm[2]), ("refused", REFUSED)):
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


@pytest.mark.parametrize("llm, verdict, deleted", [
    ((llms("showrun-llm"), llms("showrun-llm"), "[]"), "PASS 99-cleanup", []),
    (("[]", llms("gw-t1", "gw-t12"), "[]"), "PASS 99-cleanup", ["gw-t1"]),
    (("[]", llms("gw-t1"), llms("gw-t1")), "FAIL 99-cleanup (left: gw-t1)", ["gw-t1"]),
    (("[]", REFUSED, "[]"), "FAIL 99-cleanup (couldn't list apps to check)", []),
], ids=["others only", "removed", "left", "refused"])
def test_an_llm_instance_left_behind_is_seen(tmp_path, llm, verdict, deleted):
    r, gone = run(tmp_path, NONE, NONE, "", "04-daari-llm", llm=llm)
    assert verdict in r.stdout, r.stdout + r.stderr
    assert gone == deleted


@pytest.mark.parametrize("llm, why", [
    (llms("gw-t1"), "already has gw-t1"),
    (REFUSED, "couldn't list the apps"),
], ids=["name taken", "list refused"])
def test_a_run_does_not_start_unless_its_llm_name_is_free(tmp_path, llm, why):
    r, gone = run(tmp_path, NONE, NONE, "", "04-daari-llm", llm=(llm, "[]", "[]"))
    assert r.returncode == 2 and why in r.stdout, r.stdout + r.stderr
    assert not gone and not (tmp_path / "flows").exists()


def test_llm_instances_are_left_alone_when_their_flow_did_not_run(tmp_path):
    r, gone = run(tmp_path, NONE, NONE, "", "01-first-deploy", llm=(llms("gw-t1"),) * 3)
    assert "PASS 99-cleanup" in r.stdout and not gone, r.stdout + r.stderr
