#!/usr/bin/env python3
"""Write flows.json (the index the docs site reads) from FLOWS below plus each flow.yaml.

    python3 tools/manifest.py            # rewrite flows.json
    python3 tools/manifest.py --check    # exit 1 if a flow's vars and FLOWS disagree

Keep FLOWS in step with the flow files: every var in a flow.yaml needs a description here.
`recorded_at` is the date the flow's recorded_output was captured live in the sandbox (null for
scripted previews and planned flows). Update it when you re-record with tools/capture.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CLI_VERSION = "0.4.2"
SHOWRUN_VERSION = "0.1.0"

# id -> metadata. vars: name -> (description, example, required)
FLOWS = {
    "01-first-deploy": dict(
        title="Sign in and deploy your first app",
        outcome="Install the CLI, sign in, and get a public HTTPS URL for an app straight from a Git repo.",
        status="recorded", recorded_at="2026-12-07",
        vars={
            "project": ("Project to deploy into", "my-project", True),
            "app": ("Name for the new app; it becomes part of the app's URL", "hello-web", False),
            "repo": ("Public Git repository to deploy", "https://github.com/you/your-app", True),
            "branch": ("Branch to build", "main", False),
            "health_path": ("Path the flow calls to check the app is up", "/health", False),
            "health_expect": ("Text (regex) the health check response should contain", '"status":"ok"', False),
            "python": ("Python used to make the virtualenv the CLI is installed into", "python3.12", False),
            "keep": ("yes keeps the app when the flow ends; no deletes it", "yes", False),
        }),
    "02-day2-ops": dict(
        title="Day-2 operations on a running app",
        outcome="Read logs and builds, set config, restart and remove an app without leaving the terminal.",
        status="recorded", recorded_at=None,
        vars={
            "project": ("Project the app is in", "my-project", True),
            "app": ("The app to operate on", "hello-web", True),
            "repo": ("Repo for the starter app when create_app=yes", "https://github.com/you/your-app", False),
            "branch": ("Branch for the starter app", "main", False),
            "health_path": ("Path the flow calls to check the app is up", "/health", False),
            "health_expect": ("Text (regex) the health check response should contain", '"status":"ok"', False),
            "env_key": ("Environment variable name to set", "GREETING", False),
            "env_value": ("Value for that variable", "hello", False),
            "create_app": ("yes deploys a starter app first; no uses an app you already have", "no", False),
            "keep": ("yes keeps the app when the flow ends; no deletes it", "yes", False),
        }),
    "03-private-repo": dict(
        title="Deploy from a private GitHub repo",
        outcome="Deploy code from a private repository using a read-only token stored in your project.",
        status="canned", recorded_at=None,
        vars={
            "project": ("Project to deploy into", "my-project", True),
            "app": ("Name for the new app", "private-web", False),
            "private_repo": ("HTTPS URL of your private repository", "https://github.com/your-org/your-repo", True),
            "branch": ("Branch to build", "main", False),
            "git_user": ("GitHub user the token belongs to", "your-github-user", True),
            "git_secret": ("Name to store the token under in the project", "github-readonly", False),
            "health_path": ("Path the flow calls to check the app is up", "/health", False),
            "keep": ("yes keeps the app and secret when the flow ends; no deletes them", "yes", False),
        }),
    "04-daari-llm": dict(
        title="Give an app an LLM with Daari",
        outcome="Give an app an OpenAI-compatible LLM endpoint and key without bringing a provider key of your own.",
        status="recorded", recorded_at=None,
        vars={
            "project": ("Project to work in", "my-project", True),
            "app": ("Name for the chat app", "llm-chat", False),
            "instance": ("Name of the LLM instance to create (or reuse) in the project", "my-llm", False),
            "repo": ("Repository of the app to deploy", "https://github.com/clue2solve/c2a-llm-sample-app", False),
            "branch": ("Branch to build", "main", False),
            "prompt_text": ("Question the flow sends to the app's chat endpoint", "What is a PaaS?", False),
            "max_tokens": ("Longest reply to ask the model for", "80", False),
            "keep": ("yes keeps the app when the flow ends; no deletes it", "yes", False),
        }),
    "05-daari-postgres": dict(
        title="Connect an app to Postgres with Daari",
        outcome="Connect an app to your Postgres database without putting credentials in code or config files.",
        status="canned", recorded_at=None,
        vars={
            "project": ("Project to work in", "my-project", True),
            "app": ("Name for the app", "pg-hello", False),
            "db_secret": ("Name to store the database connection details under", "app-db", False),
            "repo": ("Repository of the app to deploy", "https://github.com/clue2solve/pg-hello-py", False),
            "branch": ("Branch to build", "main", False),
            "keep": ("yes keeps the app and secret when the flow ends; no deletes them", "yes", False),
        }),
    "06-daari-llm-byo": dict(
        title="Use your own LLM provider key (planned)",
        outcome="Planned: route an app's LLM calls through Daari with your own provider key.",
        status="planned", recorded_at=None,
        vars={
            "project": ("Project to work in", "my-project", True),
            "app": ("App to give the LLM to", "llm-chat", True),
            "instance": ("Name for the LLM instance", "my-openai", False),
            "provider": ("LLM provider", "openai", False),
            "provider_base_url": ("Provider's OpenAI-compatible endpoint", "https://api.openai.com/v1", False),
            "key_secret": ("Name to store your key under", "my-openai-key", False),
        }),
    "07-domains": dict(
        title="Give your app a friendly address",
        outcome="Give an app a memorable HTTPS address with a certificate, and see how to bring your own domain.",
        status="recorded", recorded_at=None,
        vars={
            "project": ("Project the app is in", "my-project", True),
            "app": ("App to give the address to", "hello-web", True),
            "label": ("The name in front of the platform domain; must be unused", "my-shop", True),
            "base_domain": ("Platform domain to use (see c2a domain list)", "apps.clue2.app", False),
            "repo": ("Repo for the starter app when create_app=yes", "https://github.com/you/your-app", False),
            "branch": ("Branch for the starter app", "main", False),
            "health_path": ("Path the flow calls to check the app is up", "/health", False),
            "health_expect": ("Text (regex) the health check response should contain", '"status":"ok"', False),
            "custom_domain": ("Your own domain, for the preview steps", "example.com", False),
            "custom_host": ("Hostname under your domain, for the preview steps", "www.example.com", False),
            "create_app": ("yes deploys a starter app first; no uses an app you already have", "no", False),
            "keep": ("yes keeps the app and address when the flow ends; no removes them", "yes", False),
        }),
    "08-mcp": dict(
        title="Connect Claude Code to Clue2App support tools",
        outcome="Let Claude Code look at your apps' builds and logs and help you fix a failed deploy.",
        status="recorded", recorded_at="2026-12-07",
        vars={
            "support_token": ("Support token from the console (Access, then Support MCP)", "c2a-support-...", True),
            "scope": ("Which Claude Code settings file to change: user or local", "user", False),
            "claude_home": ("Home directory whose Claude Code config is changed; $HOME for real use", "$HOME", True),
        }),
}


def build(check: bool = False) -> int:
    out, problems = [], []
    for fid, meta in FLOWS.items():
        flow_path = ROOT / fid / "flow.yaml"
        raw = yaml.safe_load(flow_path.read_text())
        file_vars = list((raw.get("vars") or {}).keys())
        missing = [v for v in file_vars if v not in meta["vars"]]
        extra = [v for v in meta["vars"] if v not in file_vars]
        if missing or extra:
            problems.append(f"{fid}: undocumented vars {missing}, stale vars {extra}")
        out.append({
            "id": fid,
            "flow": f"{fid}/flow.yaml",
            "cast": f"{fid}/casts/{fid}.cast",
            "title": meta["title"],
            "outcome": meta["outcome"],
            "status": meta["status"],
            "recorded_at": meta["recorded_at"],
            "cli_version": CLI_VERSION,
            "showrun_version": SHOWRUN_VERSION,
            "showcase": False,
            "vars": [
                {"name": n, "description": d, "example": e, "required": r}
                for n, (d, e, r) in meta["vars"].items() if n in file_vars
            ],
        })
    for p in problems:
        print(p, file=sys.stderr)
    if not check:
        (ROOT / "flows.json").write_text(json.dumps({"flows": out}, indent=2, ensure_ascii=False) + "\n")
    return 1 if problems else 0


def main() -> int:
    if "--readmes" in sys.argv:
        readmes()
        return 0
    return build(check="--check" in sys.argv)


# ------------------------------------------------------------------ per-flow READMEs
NOTES = {
    "01-first-deploy": """The sample app is in [`app/`](app/) (also published as
[clue2solve/c2a-test-app](https://github.com/clue2solve/c2a-test-app)). To start your own app from it, copy
`app/` into a new repository, change the routes in `app.py`, keep `requirements.txt` and the `Procfile`
(`web:` is the command that serves HTTP on `$PORT`), push, and pass your repo URL as `repo`.

`c2a login` is shown as a preview (it needs a browser). Sign in once before running the flow live.""",
    "02-day2-ops": """With `create_app=yes` (the default) the flow deploys the [01 sample app](../01-first-deploy/app/)
silently first, so it runs in an empty project. Use `create_app=no -v app=<your app> -v keep=yes` to work on
an app you already have, and press `s` to skip the delete step.

Two steps are scripted previews for now: runtime environment variables (CLI 0.4.2 needs direct cluster
access for `c2a env set/list/unset`) and rebuild (the platform reports success without starting a build).
They turn back into live steps when those are fixed.""",
    "03-private-repo": """Needs a private repository and a fine-grained GitHub token with **Contents: read-only** on just
that repository, exported as `GITHUB_TOKEN`. The token is read from the environment so it never shows up in
a recording. The output in `flow.yaml` is a scripted preview until the sandbox has a private test repo.
Any app works as the private repo's content; [01's sample](../01-first-deploy/app/) is a good start.""",
    "04-daari-llm": """The chat app is in [`app/`](app/) (published as
[clue2solve/c2a-llm-sample-app](https://github.com/clue2solve/c2a-llm-sample-app)). It reads
`OPENAI_API_KEY` and `OPENAI_BASE_URL`, so any OpenAI client library works unchanged: copy `app/`, change
the prompt handling or the page, and keep reading those two variables. `LLM_MODEL` picks the model.

An instance name can be created once per project; re-running the flow reuses it. CLI 0.4.2 has no
`c2a llm delete`, so remove instances from the console.""",
    "05-daari-postgres": """Bring-your-own database: export `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` and
`POSTGRES_PASSWORD` before running. The values are read from the environment, never from flow vars, so they
can't end up in a recording. The sample in [`app/`](app/) (published as
[clue2solve/pg-hello-py](https://github.com/clue2solve/pg-hello-py)) answers `GET /db-check` with
`{"ok": true}` when it can connect; copy it and replace `/db-check` with your own queries.

The output in `flow.yaml` is a scripted preview until the sandbox has a test database. A
platform-hosted database (created for you) is available in the console's Add App wizard but has no CLI
command yet.""",
    "06-daari-llm-byo": """Planned. Every step is a preview (`execute: false`): bringing your own provider key through the LLM
gateway isn't supported yet. The last section shows what works today, binding your own key directly as a
Daari secret.""",
    "07-domains": """Labels are global under the platform domain, so pick one nobody has used. The custom-domain steps are
previews because they need a domain you own and DNS changes at your provider. In CLI 0.4.2 `c2a domain`
commands exit 0 even when they fail, so the flow checks their output text.""",
    "08-mcp": """By default the flow changes a throwaway home directory, never your real Claude Code settings. Pass
`-v claude_home=$HOME -v support_token=<token>` to install for real, and skip the last step to keep it.
Claude Code starts the tools with the `clue2app-mcp` command: `pipx install clue2app-mcp` first.""",
}

STATUS_TEXT = {
    "recorded": "recorded live in a sandbox project",
    "canned": "scripted preview: runnable, but the output shown was not captured from a live run",
    "planned": "planned: preview only, the feature is not available yet",
}


def readmes() -> None:
    for fid, meta in FLOWS.items():
        raw = yaml.safe_load((ROOT / fid / "flow.yaml").read_text())
        names = list((raw.get("vars") or {}).keys())
        req = [n for n in names if meta["vars"][n][2]]
        vflags = " ".join(f"-v {n}=<{n}>" for n in req)
        lines = [
            f"# {meta['title']}", "",
            meta["outcome"], "",
            f"Status: **{meta['status']}** ({STATUS_TEXT[meta['status']]})"
            + (f", {meta['recorded_at']}, c2a {CLI_VERSION}." if meta["recorded_at"] else "."), "",
            "| Use | Command |", "|---|---|",
            f"| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/{fid}.cast`](casts/{fid}.cast)) |",
            f"| Read it | [RUNBOOK.md](RUNBOOK.md) |",
        ]
        if meta["status"] != "planned":
            lines += [
                f"| Do it for your app | `showrun play flow.yaml {vflags}`".rstrip() + " |",
                f"| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> {fid}` |",
            ]
        lines += ["", "## Notes", "", NOTES[fid], "", "## Variables", "",
                  "| Name | What it is | Default | Example | Required |", "|---|---|---|---|---|"]
        for n in names:
            d, e, r = meta["vars"][n]
            default = str(raw["vars"][n]).replace("|", "\\|")
            lines.append(f"| `{n}` | {d} | `{default}` | `{e}` | {'yes' if r else 'no'} |")
        (ROOT / fid / "README.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
