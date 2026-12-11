# Connect an app to Postgres with Daari

## Store the connection details

Daari keeps the database's connection details as a project secret. The values come from your shell's POSTGRES_* variables, so they never appear on screen.

```bash
c2a daari secrets create app-db \
  --from-literal POSTGRES_HOST="$POSTGRES_HOST" --from-literal POSTGRES_PORT="${POSTGRES_PORT:-5432}" \
  --from-literal POSTGRES_DB="$POSTGRES_DB" --from-literal POSTGRES_USER="$POSTGRES_USER" \
  --from-literal POSTGRES_PASSWORD="$POSTGRES_PASSWORD" | tee secret.txt
```

```text
✓ created Daari Secret app-db (<secret-name>)
  keys: POSTGRES_DB, POSTGRES_HOST, POSTGRES_PASSWORD, POSTGRES_PORT, POSTGRES_USER
```

```bash
c2a daari secrets list
```

```text
                                    Daari Secrets
┏━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━┓
┃ name          ┃ k8sName       ┃ keys                                      ┃ source ┃ cert-mgr ┃
┡━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━┩
│ app-db        │ <secret-name> │ POSTGRES_DB, POSTGRES_HOST, POSTGRES_PASS…│ manual │          │
└───────────────┴───────────────┴───────────────────────────────────────────┴────────┴──────────┘
```

## Deploy the app

The sample opens a connection and runs SELECT 1. It refuses to start until the POSTGRES_* variables are bound.

```bash
c2a app create pg-hello -g https://github.com/clue2solve/pg-hello-py -b main
```

```text

Application Deployment
========================================
  Project:     showrun-demo (showrun-demo)
  App Name:    pg-hello
  Git URL:     https://github.com/clue2solve/pg-hello-py
  Branch:      main
  Port:        8080
  Size:        SMALL
========================================

Deploying via wizard-v3...

Deployment initiated!

Next steps:
  c2a build logs pg-hello    # Monitor build progress
  c2a app list                 # See all apps
```

_Wait until `c2a build list pg-hello 2>/dev/null | grep -q Success || { sleep 5; false; }` succeeds._

## Bind the database

```bash
c2a daari secrets bind pg-hello "$DB_SECRET"
```

```text
✓ bound <secret-name> to pg-hello
```

```bash
c2a app bindings pg-hello
```

```text

pg-hello — bound Daari services (1)
  secret             app-db  <secret-name>
```

## Check the connection

_Wait until `curl -sf "$(c2a app show pg-hello -f url)/db-check" >/dev/null || { sleep 5; false; }` succeeds._

```bash
curl -s "$(c2a app show pg-hello -f url)/db-check" | jq '{ok}'
```

```text
{
  "ok": true
}
```
