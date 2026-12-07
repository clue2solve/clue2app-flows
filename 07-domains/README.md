# Give your app a friendly address

Give an app a memorable HTTPS address with a certificate, and see how to bring your own domain.

Status: **recorded** (recorded live in a sandbox project).

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/07-domains.cast`](casts/07-domains.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v project=<project> -v app=<app> -v label=<label>` |
| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> 07-domains` |

## Notes

Labels are global under the platform domain, so pick one nobody has used. The custom-domain steps are
previews because they need a domain you own and DNS changes at your provider. In CLI 0.4.2 `c2a domain`
commands exit 0 even when they fail, so the flow checks their output text.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project the app is in | `showrun-demo` | `my-project` | yes |
| `app` | App to give the address to | `hello-domain` | `hello-web` | yes |
| `label` | The name in front of the platform domain; must be unused | `showrun-hello` | `my-shop` | yes |
| `base_domain` | Platform domain to use (see c2a domain list) | `apps.clue2.app` | `apps.clue2.app` | no |
| `repo` | Repo for the starter app when create_app=yes | `https://github.com/clue2solve/c2a-test-app` | `https://github.com/you/your-app` | no |
| `branch` | Branch for the starter app | `main` | `main` | no |
| `health_path` | Path the flow calls to check the app is up | `/health` | `/health` | no |
| `health_expect` | Text (regex) the health check response should contain | `"status":"ok"` | `"status":"ok"` | no |
| `custom_domain` | Your own domain, for the preview steps | `example.com` | `example.com` | no |
| `custom_host` | Hostname under your domain, for the preview steps | `www.example.com` | `www.example.com` | no |
| `create_app` | yes deploys a starter app first; no uses an app you already have | `yes` | `no` | no |
| `keep` | yes keeps the app and address when the flow ends; no removes them | `no` | `yes` | no |
