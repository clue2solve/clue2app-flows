# Day-2 operations on a running app

Read logs and builds, set config, restart and remove an app without leaving the terminal.

Status: **recorded** (recorded live in a sandbox project), 2026-12-11, c2a 0.4.2.

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/02-day2-ops.cast`](casts/02-day2-ops.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v project=<project> -v app=<app> --keep` |
| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> 02-day2-ops` |

## Notes

If the app doesn't exist, the flow deploys the [01 sample app](../01-first-deploy/app/) quietly
first, so it also runs in an empty project. To work on your own app, pass `-v app=<your app> --keep` and press
`s` to skip the delete step.

Two steps are scripted previews for now: runtime environment variables (CLI 0.4.2 needs direct cluster
access for `c2a env set/list/unset`) and rebuild (the platform reports success without starting a build).
They turn back into live steps when those are fixed.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project the app is in | `showrun-demo` | `my-project` | yes |
| `app` | The app to operate on (a starter app is deployed if it doesn't exist) | `hello-day2` | `hello-web` | yes |
| `repo` | Repo for the starter app, if one is needed | `https://github.com/clue2solve/c2a-test-app` | `https://github.com/you/your-app` | no |
