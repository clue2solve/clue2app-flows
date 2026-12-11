# Connect Claude Code to Clue2App support tools

## Before you start

Claude Code starts the support tools with the clue2app-mcp command, so install it once: pipx install clue2app-mcp (or uv tool install clue2app-mcp).

## What's installed today

c2a mcp manages the Clue2App entries in your Claude Code settings. Nothing is installed yet.

```bash
c2a mcp list
```

```text
No Clue2App MCP entries found. Install one with `c2a mcp install support`.
```

## Register the support tools

The token comes from the console (Access, then Support MCP). It goes into the entry's env block and is never echoed.

```bash
c2a mcp install support --token "c2a-support-REPLACE-ME" --scope user --yes
```

```text
╭───────────────────────────────────── Support MCP installed ──────────────────────────────────────╮
│ Installed `clue2app-support` in ~/.claude/settings.json                                          │
│ Token fingerprint: c2a-support-REPL…                                                             │
│                                                                                                  │
│ Next step: restart Claude Code to activate.                                                      │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## Check the entry

```bash
c2a mcp list --scope user
```

```text
                                    Clue2App MCP entries
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Name             ┃ Scope ┃ Command      ┃ Token ┃ Source                                  ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ clue2app-support │ user  │ clue2app-mcp │  yes  │ ~/.claude/settings.json                 │
└──────────────────┴───────┴──────────────┴───────┴─────────────────────────────────────────┘
```

This is what c2a wrote. The token is masked here; in the file it's the real value.

```bash
sed -E 's/(c2a-support-)[A-Za-z0-9_-]+/\1****/' "$HOME/.claude/settings.json"
```

```text
{
  "mcpServers": {
    "clue2app-support": {
      "command": "clue2app-mcp",
      "args": [
        "--toolset",
        "support"
      ],
      "env": {
        "C2A_SUPPORT_TOKEN": "c2a-support-****"
      }
    }
  }
}
```

Restart Claude Code, and ask it things like "why did my last build fail?" The support tools are read-only and scoped to your projects.

## Remove it (optional)

Uninstall removes only the clue2app-support entry and keeps every other MCP server you have.

```bash
c2a mcp uninstall support --scope user --yes
```

```text
Removed `clue2app-support` from ~/.claude/settings.json. Restart Claude Code to
deactivate.
```
