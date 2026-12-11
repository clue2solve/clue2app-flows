"""Fixture repos for the site tests.

`flows_repo` is a small flows repo on disk: a recorded flow with a replay, a scripted preview,
a planned flow with no replay, a flow whose YAML carries a fake leaked token, and a flow whose
replay carries a fake leaked email. The fake secrets are assembled at runtime so no
credential-shaped string is ever committed (secret scanners read the whole history).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from flowsite.app import create_app

# Assembled, never written out whole in the source.
FAKE_GH_TOKEN = "gh" + "p_" + "Ab3" * 12
FAKE_EMAIL = "someone" + "@" + "corp-internal" + ".io"

RECORDED = """\
# Flow 01: sign in and deploy your first app.
title: Deploy your first app
vars:
  project: showrun-demo
  app: hello-showrun
  repo: https://github.com/clue2solve/c2a-test-app
  keep: 'no'   # yes keeps the app
steps:
- run: cd "$(mktemp -d)"
  hidden: true
- title: Pick a project
  say: Apps live in projects. Select {{project}}.
  run: c2a project use {{project}}
  recorded_output: |
    Active project set to: {{project}} ({{project}})
    printf '\\n__SR_8fc84fb449ab_6_%d__\\n' "$?"
- title: Deploy it
  run: c2a app create {{app}} -g {{repo}}
  recorded_output: "\\x1b[32mDeployment initiated!\\x1b[0m"
- wait_for: c2a build list {{app}} | grep -q Success
"""

CANNED = """\
# showrun flow — "Bind a Daari LLM instance to an app."
title: Bind an LLM
vars:
  app: chat
  binding: ""
steps:
- title: Bind it
  run: c2a llm bind {{app}} {{binding}}
  execute: false
  output: |
    bound {{binding}} to {{app}}
"""

PLANNED = """\
title: Custom domains <script>alert(1)</script>
vars:
  domain: example.org
steps:
- title: Add the domain
  run: c2a domains add {{domain}}
"""

LEAKY_YAML = """\
title: Leaky flow
vars:
  app: x
steps:
- run: c2a login --token %s
  recorded_output: ok
""" % FAKE_GH_TOKEN

CAST_HEADER = {"version": 2, "width": 80, "height": 20, "timestamp": 1794106487, "title": "Deploy"}


def cast(lines) -> str:
    events = [[0.1, "m", "Pick a project"], [0.2, "o", "$ c2a project use showrun-demo\r\n"],
              [0.9, "o", "Active project set to: showrun-demo\r\n"], [5.0, "m", "Deploy it"],
              [5.2, "o", "$ c2a app create hello-showrun\r\n"]] + lines
    return "\n".join([json.dumps(CAST_HEADER)] + [json.dumps(e) for e in events]) + "\n"


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_repo(root: Path, manifest: bool = True) -> Path:
    write(root, "01-first-deploy/flow.yaml", RECORDED)
    write(root, "01-first-deploy/casts/01-first-deploy.cast", cast([[6.0, "o", "Deployment initiated!\r\n"]]))
    write(root, "02-bind/flow.yaml", CANNED)
    write(root, "02-bind/casts/02-bind.cast", cast([]))
    write(root, "03-domains/flow.yaml", PLANNED)
    write(root, "04-leaky/flow.yaml", LEAKY_YAML)
    write(root, "05-leaky-cast/flow.yaml", RECORDED.replace("Deploy your first app", "Leaky replay"))
    write(root, "05-leaky-cast/casts/05-leaky-cast.cast",
          cast([[6.0, "o", "Logged in as \x1b[1m" + FAKE_EMAIL + "\x1b[0m\r\n"]]))
    # Not flows: skipped by discovery.
    write(root, "_legacy/old/flow.yaml", PLANNED)
    write(root, "tools/flow.yaml", PLANNED)
    write(root, "site/flow.yaml", PLANNED)
    if manifest:
        write(root, "flows.json", json.dumps({"flows": [
            {"id": "01-first-deploy", "outcome": "Ship an app from Git and get a live URL.",
             "recorded_at": "2026-12-07", "cli_version": "0.4.2",
             "vars": [{"name": "project", "description": "Your project", "example": "showrun-demo", "required": True},
                      {"name": "app", "example": "hello-showrun", "required": True},
                      {"name": "repo", "required": True},
                      {"name": "keep", "required": False}]},
            {"id": "02-bind", "status": "canned", "area": "Daari services"},
            {"id": "03-domains"},
            {"id": "04-leaky"},
            {"id": "05-leaky-cast"},
            {"id": "legacy-old", "flow": "_legacy/old/flow.yaml"},
            {"id": "06-missing"},
            {"id": "07-escape", "flow": "../outside/flow.yaml"},
        ]}))
    return root


FLOW_IDS = ["01-first-deploy", "02-bind", "03-domains", "05-leaky-cast", "legacy-old"]
UNAVAILABLE_IDS = ["04-leaky", "06-missing", "07-escape"]


@pytest.fixture()
def flows_repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path / "repo")


@pytest.fixture()
def app(flows_repo: Path):
    return create_app(flows_repo)


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app)
