# Connect an app to Postgres with Daari

Connect an app to your Postgres database without putting credentials in code or config files.

Status: **canned** (scripted preview: runnable, but the output shown was not captured from a live run).

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/05-daari-postgres.cast`](casts/05-daari-postgres.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v project=<project>` |
| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> 05-daari-postgres` |

## Notes

Bring-your-own database: export `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` and
`POSTGRES_PASSWORD` before running. The values are read from the environment, never from flow vars, so they
can't end up in a recording. The sample in [`app/`](app/) (published as
[clue2solve/pg-hello-py](https://github.com/clue2solve/pg-hello-py)) answers `GET /db-check` with
`{"ok": true}` when it can connect; copy it and replace `/db-check` with your own queries.

The output in `flow.yaml` is a scripted preview until the sandbox has a test database. A
platform-hosted database (created for you) is available in the console's Add App wizard but has no CLI
command yet.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project to work in | `showrun-demo` | `my-project` | yes |
| `app` | Name for the app | `pg-hello` | `pg-hello` | no |
| `db_secret` | Name to store the database connection details under | `app-db` | `app-db` | no |
| `repo` | Repository of the app to deploy | `https://github.com/clue2solve/pg-hello-py` | `https://github.com/clue2solve/pg-hello-py` | no |
| `branch` | Branch to build | `main` | `main` | no |
| `keep` | yes keeps the app and secret when the flow ends; no deletes them | `no` | `yes` | no |
