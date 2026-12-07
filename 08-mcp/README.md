# Connect Claude Code to Clue2App support tools

Let Claude Code look at your apps' builds and logs and help you fix a failed deploy.

Status: **recorded** (recorded live in a sandbox project), 2026-12-07, c2a 0.4.2.

| Use | Command |
|---|---|
| Watch the recorded run | `showrun play flow.yaml --offline` (or [`casts/08-mcp.cast`](casts/08-mcp.cast)) |
| Read it | [RUNBOOK.md](RUNBOOK.md) |
| Do it for your app | `showrun play flow.yaml -v support_token=<support_token> -v claude_home=<claude_home>` |
| Test it in a sandbox | `../run-sandbox-tests.sh -p <sandbox-project> 08-mcp` |

## Notes

By default the flow changes a throwaway home directory, never your real Claude Code settings. Pass
`-v claude_home=$HOME -v support_token=<token>` to install for real, and skip the last step to keep it.
Claude Code starts the tools with the `clue2app-mcp` command: `pipx install clue2app-mcp` first.

## Variables

| Name | What it is | Default | Example | Required |
|---|---|---|---|---|
| `support_token` | Support token from the console (Access, then Support MCP) | `c2a-support-REPLACE-ME` | `c2a-support-...` | yes |
| `scope` | Which Claude Code settings file to change: user or local | `user` | `user` | no |
| `claude_home` | Home directory whose Claude Code config is changed; $HOME for real use | `/tmp/c2a-mcp-demo` | `$HOME` | yes |
