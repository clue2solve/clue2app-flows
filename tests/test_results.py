"""tools/results.py: a local flow (no c2a, no network) gives the expected JUnit and JSON."""
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))

import results  # noqa: E402

FLOW = """
title: local
settings: {timeout: 20, stop_on_failure: true}
vars: {name: world}
setup:
- "true"
steps:
- title: Greet
  run: echo hello {{name}}
  expect_output: ^hello 
- run: test -n "{{name}}"
  hidden: true
- title: Leaky
  run: |
    printf 'token: ghp_abcdefghijklmnopqrstuvwxyz0123\\nme@example.com kpack\\n'; false
- title: Later
  run: echo never
"""

DIES = """
title: dies
steps:
- title: Exits the shell
  run: exit 4
- title: After
  run: echo after
"""


def test_scrub_masks_what_scrub_check_flags():
    out = results.clean("me@example.com 123456789012 Knative coordinator.default arn:aws:iam::1")
    for bad in ("@example.com", "123456789012", "Knative", "coordinator.", "arn:aws"):
        assert bad not in out


def test_run_and_summary(tmp_path):
    flow = tmp_path / "flow.yaml"
    flow.write_text(FLOW)
    out = tmp_path / "out"
    rc = results.main(["run", str(flow), "--flow-id", "99-local", "--out", str(out), "-x", "-v", "name=run42"])
    assert rc == 1
    suite = ET.parse(out / "99-local.xml").getroot()
    assert suite.get("tests") == "5" and suite.get("failures") == "1" and suite.get("skipped") == "1"
    cases = {c.get("name"): c for c in suite.iter("testcase")}
    assert cases["01 Greet"].find("failure") is None
    assert "hello {{name}}" in cases["01 Greet"].find("system-out").text  # -v values masked
    # the name uses the flow's default vars, so it stays the same from run to run
    hidden = cases["02 test -n \"world\""]
    assert hidden.get("classname") == "99-local.setup" and 'test -n "{{name}}"' in hidden.find("system-out").text
    fail = cases["03 Leaky"].find("failure")
    assert fail is not None and "exit 1" in fail.get("message")
    assert "ghp_" not in fail.text and "<github-token>" in fail.text and "@example.com" not in fail.text
    assert cases["04 Later"].find("skipped") is not None

    rc = results.main(["summary", "--out", str(out), "--project", "p", "--started", "2026-12-12T00:00:00Z",
                       "--skip", "06-x=planned"])
    assert rc == 0
    run = json.loads((out / "run.json").read_text())
    assert run["run"]["counts"] == {"pass": 0, "fail": 1, "skip": 1}
    assert run["run"]["showrun_version"]
    step = next(f for f in run["flows"] if f["id"] == "99-local")["steps"][3]
    assert step["title"] == "Leaky" and step["exit_code"] == 1 and step["command"].startswith("printf")


def test_shell_exit_is_a_failed_step(tmp_path):
    flow = tmp_path / "flow.yaml"
    flow.write_text(DIES)
    out = tmp_path / "out"
    assert results.main(["run", str(flow), "--flow-id", "98-dies", "--out", str(out)]) == 1
    steps = json.loads((out / "98-dies.json").read_text())["flow"]["steps"]
    assert [s["status"] for s in steps] == ["fail", "skip"]


SECRETS = """
title: secrets
settings:
  redact: ['hunter[0-9]+']
vars: {repo: public/repo}
steps:
- title: Clone
  run: echo cloning {{repo}} with $POSTGRES_PASSWORD and hunter42; false
- title: Key
  run: |
    printf -- '-----BEGIN RSA PRIVATE KEY-----\\nAAAAsecretbody\\n-----END RSA PRIVATE KEY-----\\nAuthorization: Bearer opaqueTOKENvalue123\\n'; false
"""


def test_redact_rules_exact_values_and_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "plainpw999")
    flow = tmp_path / "flow.yaml"
    flow.write_text(SECRETS)
    out = tmp_path / "out"
    results.main(["run", str(flow), "--flow-id", "97-secrets", "--out", str(out),
                  "-v", "repo=acme/private-thing", "-v", "project=sandbox-p"])
    text = (out / "97-secrets.xml").read_text() + (out / "97-secrets.json").read_text()
    for leak in ("acme/private-thing", "plainpw999", "hunter42", "secretbody", "opaqueTOKENvalue123"):
        assert leak not in text, leak
    assert "{{repo}}" in text and "{{env:POSTGRES_PASSWORD}}" in text and "<private-key>" in text
    data = json.loads((out / "97-secrets.json").read_text())
    assert data["meta"]["project"] == "sandbox-p"          # the sandbox project stays readable
    assert data["flow"]["vars"] == ["project", "repo"]       # names only
    assert data["meta"]["runner_host"].startswith(("host-", "github-actions"))


def test_cleanup_check_is_recorded_as_a_flow(tmp_path):
    out = tmp_path / "out"
    assert results.main(["cleanup", "--out", str(out), "--project", "p", "--status", "fail",
                         "--detail", "left: first-r42"]) == 0
    suite = ET.parse(out / "99-cleanup.xml").getroot()
    assert suite.get("name") == "99-cleanup" and suite.get("failures") == "1"
    [case] = suite.iter("testcase")
    assert case.find("failure").get("message") == "left: first-r42"
    results.main(["summary", "--out", str(out), "--project", "p", "--started", "2026-12-12T00:00:00Z"])
    run = json.loads((out / "run.json").read_text())
    assert run["run"]["status"] == "fail" and run["flows"][0]["id"] == "99-cleanup"
    assert results.main(["cleanup", "--out", str(out), "--status", "pass"]) == 0
    assert ET.parse(out / "99-cleanup.xml").getroot().get("failures") == "0"
