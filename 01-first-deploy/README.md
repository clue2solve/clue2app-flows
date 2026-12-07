# Sign in and deploy your first app

Install the CLI, sign in, and get a public HTTPS URL for an app straight from a Git repo.

Status: **recorded** (recorded live in a sandbox project), 2026-12-07, c2a 0.4.2.

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/01-first-deploy.cast`](casts/01-first-deploy.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v project=<project> -v repo=<repo>` |
| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> 01-first-deploy` |

## Notes

The sample app is in [`app/`](app/) (also published as
[clue2solve/c2a-test-app](https://github.com/clue2solve/c2a-test-app)). To start your own app from it, copy
`app/` into a new repository, change the routes in `app.py`, keep `requirements.txt` and the `Procfile`
(`web:` is the command that serves HTTP on `$PORT`), push, and pass your repo URL as `repo`.

`c2a login` is shown as a preview (it needs a browser). Sign in once before running the flow live.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project to deploy into | `showrun-demo` | `my-project` | yes |
| `app` | Name for the new app; it becomes part of the app's URL | `hello-showrun` | `hello-web` | no |
| `repo` | Public Git repository to deploy | `https://github.com/clue2solve/c2a-test-app` | `https://github.com/you/your-app` | yes |
| `branch` | Branch to build | `main` | `main` | no |
| `health_path` | Path the flow calls to check the app is up | `/health` | `/health` | no |
| `health_expect` | Text (regex) the health check response should contain | `"status":"ok"` | `"status":"ok"` | no |
| `python` | Python used to make the virtualenv the CLI is installed into | `python3.12` | `python3.12` | no |
| `keep` | yes keeps the app when the flow ends; no deletes it | `no` | `yes` | no |
