# Give an app an LLM with Daari

Give an app an OpenAI-compatible LLM endpoint and key without bringing a provider key of your own.

Status: **planned** (planned: preview only, the feature is not available yet).

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/04-daari-llm.cast`](casts/04-daari-llm.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |

## Notes

The chat app is in [`app/`](app/) (published as
[clue2solve/c2a-llm-sample-app](https://github.com/clue2solve/c2a-llm-sample-app)). It reads
`OPENAI_API_KEY` and `OPENAI_BASE_URL`, so any OpenAI client library works unchanged: copy `app/`, change
the prompt handling or the page, and keep reading those two variables. `LLM_MODEL` picks the model.

Not recorded yet: binding the app to the LLM fails in the sandbox today (SCK-839). The flow makes a
new LLM instance and deletes it at the end, so use a name that the project doesn't have yet.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project to work in | `showrun-demo` | `my-project` | yes |
| `app` | Name for the chat app | `llm-chat` | `llm-chat` | no |
| `instance` | Name of the LLM instance to create in the project | `showrun-llm` | `my-llm` | no |
| `repo` | Repository of the app to deploy | `https://github.com/clue2solve/c2a-llm-sample-app` | `https://github.com/clue2solve/c2a-llm-sample-app` | no |
