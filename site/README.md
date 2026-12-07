# The flows website

A small Python web app that serves every flow in this repo: read the commands, run the flow
guided with showrun, watch the recorded run, or fill in your own values and download the flow as
a template. It is deployed on Clue2App from the repo root (`Procfile`, `requirements.txt`).

| Route | What it shows |
|---|---|
| `/` | Every flow as a card (outcome, status, area, command count, replay or not), with status and area filters |
| `/flows/<id>` | The flow: outcome and status, the "Use this flow for your app" panel, and three tabs: CLI commands, Run with showrun, Recorded run |
| `/flows/<id>/flow.yaml` | The flow file as it is in the repo |
| `/flows/<id>/cast` | The replay (asciicast), when the flow has one |
| `/healthz` | `{"ok": true, "flows": n, "unavailable": n, "replays": n}` |

## How a flow gets on the site

The app reads the repo once at startup, in place:

- If `flows.json` exists at the repo root it decides which flows are listed, in what order, and
  their metadata. Same schema as the clue2app.ai docs sync:

  ```json
  {"flows": [{"id": "01-first-deploy",
              "flow": "01-first-deploy/flow.yaml",
              "cast": "01-first-deploy/casts/01-first-deploy.cast",
              "title": "Deploy your first app",
              "outcome": "Ship a Python app from a Git repo and get a live URL.",
              "status": "recorded",
              "area": "Apps",
              "recorded_at": "2026-12-07",
              "cli_version": "0.4.2",
              "vars": [{"name": "project", "description": "Your clue2app project",
                        "example": "showrun-demo", "required": true}]}]}
  ```

  Only `id` is needed. `flow` defaults to `<id>/flow.yaml`, `cast` to `<id>/casts/<id>.cast`,
  `title` to the YAML's `title:`, `outcome` to the YAML's first comment line, `status`
  (`recorded` | `canned` | `planned`) is inferred from the steps, `area` from the commands
  (Apps, Daari services, Domains, AI assistants), and `vars` from the YAML's `vars:` (a var is
  required when a visible command uses it).
- Without `flows.json`, every top-level `*/flow.yaml` is a flow (folders starting with `.` or
  `_`, and `site/` and `tools/`, are skipped). The id is the folder name, so keep folder names
  stable: they are the URLs.

A new flow appears after the next rebuild of the app.

## Scrub gate

At startup every flow file, cast (decoded, colour codes stripped) and `flows.json` entry is
scanned for tokens, JWTs, login links, email addresses, AWS account IDs and ARNs, private keys
and connection strings (the same rules as the clue2app.ai docs sync). A flow that fails is listed
as unavailable and its page and files are not served; a cast that fails is withheld and the flow
is served without a replay. The log names the file, line and rule, never the matched text.

## Run it locally

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r site/requirements-dev.txt
.venv/bin/uvicorn --app-dir site flowsite.app:app --port 8097 --reload
.venv/bin/pytest
```

`FLOWS_DIR=/path/to/flows` serves another folder with the same layout (and adds it to the
"real flows render" test). `FLOWS_REPO_URL` changes the GitHub base used for "on GitHub" links.

## What it doesn't do

No database, no accounts, no outbound calls. Values typed into a flow page stay in the browser
(localStorage); the download is built in the browser. The only third-party asset is
asciinema-player 3.17.0, loaded from a pinned jsDelivr URL with subresource integrity; the
Content-Security-Policy allows nothing else.
