# Give your app a friendly address

Give an app a memorable HTTPS address with a certificate, and see how to bring your own domain.

Status: **planned** (planned: preview only, the feature is not available yet).

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/07-domains.cast`](casts/07-domains.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |

## Notes

Labels are global under the platform domain, so pick one nobody has used. The custom-domain steps are
previews because they need a domain you own and DNS changes at your provider. Not recorded yet: the
platform domain never becomes reachable today (SCK-841).

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project the app is in | `showrun-demo` | `my-project` | yes |
| `app` | App to give the address to (a starter app is deployed if it doesn't exist) | `hello-domain` | `hello-web` | yes |
| `label` | The name in front of apps.clue2.app; must be unused | `showrun-hello` | `my-shop` | yes |
| `repo` | Repo for the starter app, if one is needed | `https://github.com/clue2solve/c2a-test-app` | `https://github.com/you/your-app` | no |
