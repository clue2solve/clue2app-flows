# Day-2 operations on a running app

Read logs and builds, set config, restart and remove an app without leaving the terminal.

Status: **recorded** (recorded live in a sandbox project).

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/02-day2-ops.cast`](casts/02-day2-ops.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v project=<project> -v app=<app>` |
| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> 02-day2-ops` |

## Notes

With `create_app=yes` (the default) the flow deploys the [01 sample app](../01-first-deploy/app/)
silently first, so it runs in an empty project. Use `create_app=no -v app=<your app> -v keep=yes` to work on
an app you already have, and press `s` to skip the delete step.

Two steps are scripted previews for now: runtime environment variables (CLI 0.4.2 needs direct cluster
access for `c2a env set/list/unset`) and rebuild (the platform reports success without starting a build).
They turn back into live steps when those are fixed.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project the app is in | `showrun-demo` | `my-project` | yes |
| `app` | The app to operate on | `hello-day2` | `hello-web` | yes |
| `repo` | Repo for the starter app when create_app=yes | `https://github.com/clue2solve/c2a-test-app` | `https://github.com/you/your-app` | no |
| `branch` | Branch for the starter app | `main` | `main` | no |
| `health_path` | Path the flow calls to check the app is up | `/health` | `/health` | no |
| `health_expect` | Text (regex) the health check response should contain | `"status":"ok"` | `"status":"ok"` | no |
| `env_key` | Environment variable name to set | `GREETING` | `GREETING` | no |
| `env_value` | Value for that variable | `hello-from-day2` | `hello` | no |
| `create_app` | yes deploys a starter app first; no uses an app you already have | `yes` | `no` | no |
| `keep` | yes keeps the app when the flow ends; no deletes it | `no` | `yes` | no |
