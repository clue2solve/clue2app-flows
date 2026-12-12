# clue2app-flows

Runnable flows for the Clue2App CLI (`c2a`). Each flow is one [showrun](https://pypi.org/project/showrun-cli/)
file, `flow.yaml`, and the same file is used three ways:

- **Docs:** a replay (`casts/<id>.cast`, plays in asciinema-player or `showrun replay`) and a Markdown runbook (`RUNBOOK.md`).
- **Task template:** `showrun play flow.yaml -v project=<yours> -v app=<yours>` walks you through doing the task for real, one Enter at a time.
- **Integration test:** `showrun check flow.yaml` runs every step unattended against a sandbox project, checks the output, cleans up, and exits 1 on failure.

```bash
pip install 'showrun-cli>=0.2' clue2app-cli     # commands: showrun, c2a
c2a login
cd 01-first-deploy
showrun play flow.yaml --offline                         # watch the recorded run
showrun play flow.yaml -v project=my-project -v app=hello-web --keep   # do it
```

## Flows

| Flow | You get | Status |
|---|---|---|
| [01-first-deploy](01-first-deploy/) | Install the CLI, sign in, and get a public HTTPS URL for an app straight from a Git repo. | recorded |
| [02-day2-ops](02-day2-ops/) | Read logs and builds, set config, restart and remove an app without leaving the terminal. | recorded (two preview steps; the delete check fails until SCK-837) |
| [03-private-repo](03-private-repo/) | Deploy code from a private repository using a read-only token stored in your project. | scripted preview |
| [04-daari-llm](04-daari-llm/) | Give an app an OpenAI-compatible LLM endpoint and key without bringing a provider key of your own. | not yet recorded: binding the app to the LLM fails in the sandbox today (SCK-839) |
| [05-daari-postgres](05-daari-postgres/) | Connect an app to your Postgres database without putting credentials in code or config files. | scripted preview |
| [06-daari-llm-byo](06-daari-llm-byo/) | Planned: route an app's LLM calls through Daari with your own provider key. | planned |
| [07-domains](07-domains/) | Give an app a memorable HTTPS address with a certificate, and see how to bring your own domain. | not yet recorded: the platform domain never becomes reachable today (SCK-841) |
| [08-mcp](08-mcp/) | Let Claude Code look at your apps' builds and logs and help you fix a failed deploy. | recorded |

`flows.json` lists the same flows with their variables, status and recording date; the docs site reads it.
**Status** means: *recorded*, the output in `flow.yaml` was captured from a live run in a sandbox project;
*scripted preview*, the flow runs for real, but the output shown was written from the CLI's output format
because the sandbox lacks the inputs (a private repo, a database); *planned*, the feature isn't available yet.

### By use

- **Learn / docs:** every flow's `RUNBOOK.md` and `casts/`. Start with 01, then 07 and 04.
- **Templates you can run on your own apps:** 01, 02, 03, 04, 05, 07, 08. Every name, URL and value is a
  variable (see each flow's README); pass `--keep` so the flow doesn't clean up what it made. 02 and 07
  work on an app you already have (or deploy a starter app if it doesn't exist).
- **Integration tests:** 01, 02, 04, 07, 08 run unattended against a sandbox project; 03 and 05 run when
  their inputs are provided.

## Running the tests

```bash
./run-sandbox-tests.sh -p <sandbox-project>        # all runnable flows, unique names per run
./run-sandbox-tests.sh -p <sandbox-project> -a     # same, with a second set of names
./run-sandbox-tests.sh -p <sandbox-project> 07-domains
./run-sandbox-tests.sh -p <sandbox-project> --results out/   # also write out/<flow>.xml and out/run.json
```

With `--results <dir>` (or `-r <dir>`) each flow also produces a JUnit file (`<flow>.xml`: one test suite
per flow, one test case per step, hidden steps and setup under `<flow>.setup`) and the run produces
`run.json` with the run's metadata (CLI and showrun versions, project, times, runner host, each flow
file's git SHA) and, for every step, its command, exit code, duration, expected output and the last 40
lines of output. All text is scrubbed: the flow's own `redact` rules, every `-v` value but the
project's name and every secret environment value (shown as `{{name}}`), private keys and bearer
tokens, then the same rules as recordings; `tools/scrub-check.sh` passes on the results. `tools/results.py` does the work; run `python -m pytest tests` to test it.

The runner refuses to run against the platform's own project, selects the sandbox project and verifies it
before anything else, and switches your CLI back to the project you had selected when it ends. Flows that
change things also select the project in their `requires:` block and run nothing if they can't. Set `C2A_TOKEN` to run
with a throwaway home directory (CI); `GITHUB_TOKEN` + `C2A_FLOW_PRIVATE_REPO` + `C2A_FLOW_GIT_USER` enable
03, and `POSTGRES_*` enable 05. It runs with `KUBECONFIG=/dev/null`, because a few CLI commands fall back
to direct cluster access.

Nothing is left behind. Every app a run makes ends in the run's suffix (`-s`, else `$C2A_RUN_ID`,
else a timestamp; lowercase letters, digits and dashes only), and each flow deletes what it made in its
cleanup steps. After the flows, the runner lists the sandbox project's apps, deletes any that still carry
one of this run's exact app names (such as `first-<suffix>`), and checks again: anything still there is reported as `FAIL 99-cleanup (left: …)` and fails
the run, and so does a list that can't be read. With `--results`, this check is also written as flow
`99-cleanup` (`99-cleanup.xml` and in `run.json`). Project names may hold only letters, digits, spaces and
`_ . -`. CLI 0.4.2 has no `c2a llm delete`, so 04 reuses one LLM instance rather than making one per run.

## Layout

```
<NN>-<slug>/
  flow.yaml          the flow (with recorded_output for --offline / --fallback)
  README.md          what it does, how to run it, its variables
  RUNBOOK.md         showrun export -f md
  casts/<id>.cast    showrun render --offline --width 100 --height 28
  app/               sample app, where the flow deploys one (a starter you can copy)
flows.json           index for the docs site (tools/manifest.py)
run-sandbox-tests.sh
tools/capture.py     run a flow live once and save scrubbed output as recorded_output
tools/manifest.py    write flows.json and the per-flow READMEs
tools/results.py     JUnit and run.json results for run-sandbox-tests.sh --results
tools/scrub-check.sh publication gate: run before every push
```

## Re-recording a flow

```bash
export KUBECONFIG=/dev/null
$(head -1 "$(command -v showrun)" | cut -c3-) tools/capture.py 07-domains/flow.yaml
showrun render 07-domains/flow.yaml --offline -o 07-domains/casts/07-domains.cast --width 100 --height 28
showrun export 07-domains/flow.yaml -f md > 07-domains/RUNBOOK.md
python3 tools/manifest.py                     # update recorded_at in tools/manifest.py first
```

`capture.py` scrubs tokens, keys, emails, account IDs, internal host names and connection strings, turns
the run's names back into `{{var}}` placeholders, and refuses to save if anything sensitive survives.
Sample apps can't be deployed from a sub-folder of this repo yet (the CLI has no `--subdir`), so the flows
deploy the published single-app repos by default.
