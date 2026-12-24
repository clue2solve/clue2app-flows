# Sign in and deploy your first app

Install the CLI, sign in, and get a public HTTPS URL for an app straight from a Git repo.

Status: **recorded** (recorded live in a sandbox project), 2026-12-24, c2a 0.5.0.

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/01-first-deploy.cast`](casts/01-first-deploy.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v project=<project> -v repo=<repo> --keep` |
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
| `app` | Name for the new app; it becomes part of the app's URL | `my-first-app` | `hello-app` | no |
| `repo` | Public Git repository to deploy; the example is a small test app you can use as is | `https://github.com/clue2solve/c2a-test-app` | `https://github.com/clue2solve/c2a-test-app` | yes |
