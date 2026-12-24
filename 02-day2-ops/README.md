# Look after a running app

Check that an app is up, read its logs and builds, restart it and delete it, all from the terminal.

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

Setting environment variables and rebuilding aren't in this flow yet: with today's CLI they don't work for
everyone. They come back as live steps when they do.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project the app is in | `showrun-demo` | `my-project` | yes |
| `app` | The app to look after; with showrun, a starter app is deployed if it doesn't exist | `hello-day2` | `hello-web` | yes |
| `repo` | Repo for the starter app, if one is needed | `https://github.com/clue2solve/c2a-test-app` | `https://github.com/clue2solve/c2a-test-app` | no |
