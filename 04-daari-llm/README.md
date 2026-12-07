# Give an app an LLM with Daari

Give an app an OpenAI-compatible LLM endpoint and key without bringing a provider key of your own.

Status: **recorded** (recorded live in a sandbox project).

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/04-daari-llm.cast`](casts/04-daari-llm.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v project=<project>` |
| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> 04-daari-llm` |

## Notes

The chat app is in [`app/`](app/) (published as
[clue2solve/c2a-llm-sample-app](https://github.com/clue2solve/c2a-llm-sample-app)). It reads
`OPENAI_API_KEY` and `OPENAI_BASE_URL`, so any OpenAI client library works unchanged: copy `app/`, change
the prompt handling or the page, and keep reading those two variables. `LLM_MODEL` picks the model.

An instance name can be created once per project; re-running the flow reuses it. CLI 0.4.2 has no
`c2a llm delete`, so remove instances from the console.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project to work in | `showrun-demo` | `my-project` | yes |
| `app` | Name for the chat app | `llm-chat` | `llm-chat` | no |
| `instance` | Name of the LLM instance to create (or reuse) in the project | `showrun-llm` | `my-llm` | no |
| `repo` | Repository of the app to deploy | `https://github.com/clue2solve/c2a-llm-sample-app` | `https://github.com/clue2solve/c2a-llm-sample-app` | no |
| `branch` | Branch to build | `main` | `main` | no |
| `prompt_text` | Question the flow sends to the app's chat endpoint | `In one sentence, what is a platform-as-a-service?` | `What is a PaaS?` | no |
| `max_tokens` | Longest reply to ask the model for | `80` | `80` | no |
| `keep` | yes keeps the app when the flow ends; no deletes it | `no` | `yes` | no |
