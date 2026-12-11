# Deploy from a private GitHub repo

Deploy code from a private repository using a read-only token stored in your project.

Status: **canned** (scripted preview: runnable, but the output shown was not captured from a live run).

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/03-private-repo.cast`](casts/03-private-repo.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v project=<project> -v private_repo=<private_repo> -v git_user=<git_user>` |
| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> 03-private-repo` |

## Notes

Needs a private repository and a fine-grained GitHub token with **Contents: read-only** on just
that repository, exported as `GITHUB_TOKEN`. The token is read from the environment so it never shows up in
a recording. The output in `flow.yaml` is a scripted preview until the sandbox has a private test repo.
Any app works as the private repo's content; [01's sample](../01-first-deploy/app/) is a good start.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project to deploy into | `showrun-demo` | `my-project` | yes |
| `app` | Name for the new app | `private-hello` | `private-web` | no |
| `private_repo` | HTTPS URL of your private repository | `https://github.com/your-org/your-private-repo` | `https://github.com/your-org/your-repo` | yes |
| `branch` | Branch to build | `main` | `main` | no |
| `git_user` | GitHub user the token belongs to | `your-github-user` | `your-github-user` | yes |
| `git_secret` | Name to store the token under in the project | `github-readonly` | `github-readonly` | no |
| `health_path` | Path the flow calls to check the app is up | `/health` | `/health` | no |
| `keep` | yes keeps the app and secret when the flow ends; no deletes them | `no` | `yes` | no |
