"""The flows' own checks on what c2a prints, run in showrun's shell with a stub c2a
that prints what 0.8.0 prints. From the daily run of 2026-12-29, where flows 01, 02,
04 and 07 failed on a platform that had done what they asked."""
import os
from pathlib import Path

import pytest
from showrun.engine import run_step
from showrun.model import load_demo
from showrun.shell import Shell

ROOT = Path(__file__).resolve().parent.parent
URL = "https://app-t1.sandbox.apps.clue2.app"
# c2a prints this at 100 columns, so the API's address starts a line.
MISSING = ("Error getting service app-t1: 404 Client Error: Not Found for url: \n"
           "https://api.example.test/api/kn-service/app-t1?ns=sandbox\nService not found")
C2A = """#!/bin/sh
case "$1 $2" in
  "app show") if [ -f "$STUB/later" ]; then cat "$STUB/show"; mv "$STUB/later" "$STUB/show"
              else cat "$STUB/show"; fi;;
  "app create") echo "$3" >> "$STUB/created";;
  "llm create") cat "$STUB/llm"; grep -q created "$STUB/llm";;
  "llm delete") echo "$3" >> "$STUB/deleted";;
esac
"""
with_address = [p.parent.name for p in sorted(ROOT.glob("0*/flow.yaml")) if "app show {{app}} -f url" in p.read_text()]
with_setup = [f for f in with_address if load_demo(ROOT / f / "flow.yaml").setup]


@pytest.fixture
def flow(tmp_path):
    shells = []

    def start(name, show, later=None):
        (tmp_path / "c2a").write_text(C2A)
        (tmp_path / "c2a").chmod(0o755)
        (tmp_path / "show").write_text(show + "\n")
        if later:
            (tmp_path / "later").write_text(later + "\n")
        demo = load_demo(ROOT / name / "flow.yaml", {"app": "app-t1", "project": "sandbox"})
        env = {"STUB": str(tmp_path), "PATH": f"{tmp_path}:{os.environ['PATH']}", **demo.settings.env}
        shells.append(Shell(cwd=str(tmp_path), env=env))
        return demo, shells[-1]

    yield start
    for sh in shells:
        sh.close()


def address_step(demo):
    step = next(s for s in demo.steps if s.run and s.run.startswith("c2a app show"))
    step.retry, step.retry_every = 1, 0.05
    return step


def test_all_flows_are_covered():
    assert with_address == ["01-first-deploy", "02-day2-ops", "03-private-repo", "04-daari-llm",
                            "05-daari-postgres", "07-domains"]
    assert with_setup == ["02-day2-ops", "07-domains"]


@pytest.mark.parametrize("name", with_address)
def test_an_error_is_not_an_address(flow, name):
    demo, sh = flow(name, MISSING)
    assert not run_step(sh, address_step(demo)).ok


@pytest.mark.parametrize("name", with_address)
def test_the_address_is_taken_once_the_app_has_one(flow, name):
    demo, sh = flow(name, MISSING, later=URL)
    if demo.steps[0].hidden and "activate" in demo.steps[0].run:
        assert run_step(sh, demo.steps[0]).ok
    step = address_step(demo)
    out = run_step(sh, step)
    assert out.ok and out.result.output.strip() == URL, out
    if step.capture:
        assert sh.run('printf %s "$APP_URL"').output.strip() == URL


@pytest.mark.parametrize("name", with_setup)
@pytest.mark.parametrize("show, made", [(MISSING, True), (URL, False)], ids=["no app yet", "app is there"])
def test_the_starter_app_is_made_when_it_is_missing(flow, tmp_path, name, show, made):
    demo, sh = flow(name, show)
    for command in demo.setup:
        assert sh.run(getattr(command, "run", command)).exit_code == 0
    assert (tmp_path / "created").exists() == made


LLM = "llm-1767-gw-t1-binding"


@pytest.mark.parametrize("said, made", [
    (f"✓ created LLM Gateway instance 'gw-t1' — binding secret: {LLM}\n"
     f"  bind to an app: c2a daari llm bind <app-name> {LLM}\n", True),
    (f'Error creating llm instance \'gw-t1\': 424 Create secret error: secrets "{LLM}" already exists\n', False),
], ids=["made", "name taken"])
def test_the_llm_instance_is_deleted_only_if_the_flow_made_it(flow, tmp_path, said, made):
    demo, sh = flow("04-daari-llm", URL)
    (tmp_path / "llm").write_text(said)
    step = next(s for s in demo.steps if s.run and s.run.startswith("c2a llm create"))
    out = run_step(sh, step)
    assert out.ok == made, out
    for command in demo.cleanup:
        sh.run(command)
    deleted = tmp_path / "deleted"
    assert (deleted.read_text().split() if deleted.exists() else []) == ([LLM] if made else [])
