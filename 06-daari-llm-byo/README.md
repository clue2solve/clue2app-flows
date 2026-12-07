# Use your own LLM provider key (planned)

Planned: route an app's LLM calls through Daari with your own provider key.

Status: **planned** (planned: preview only, the feature is not available yet).

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/06-daari-llm-byo.cast`](casts/06-daari-llm-byo.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |

## Notes

Planned. Every step is a preview (`execute: false`): bringing your own provider key through the LLM
gateway isn't supported yet. The last section shows what works today, binding your own key directly as a
Daari secret.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `project` | Project to work in | `showrun-demo` | `my-project` | yes |
| `app` | App to give the LLM to | `llm-chat` | `llm-chat` | yes |
| `instance` | Name for the LLM instance | `my-openai` | `my-openai` | no |
| `provider` | LLM provider | `openai` | `openai` | no |
| `provider_base_url` | Provider's OpenAI-compatible endpoint | `https://api.openai.com/v1` | `https://api.openai.com/v1` | no |
| `key_secret` | Name to store your key under | `my-openai-key` | `my-openai-key` | no |
