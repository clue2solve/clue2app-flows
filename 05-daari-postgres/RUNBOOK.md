# Connect an app to Postgres with Daari

## Store the connection details

Daari keeps your database's connection details as a project secret.

```bash
c2a daari secrets create app-db \
  --from-literal POSTGRES_HOST="$POSTGRES_HOST" \
  --from-literal POSTGRES_PORT="$POSTGRES_PORT" \
  --from-literal POSTGRES_DB="$POSTGRES_DB" \
  --from-literal POSTGRES_USER="$POSTGRES_USER" \
  --from-literal POSTGRES_PASSWORD="$POSTGRES_PASSWORD"
```

```text
✓ created Daari Secret app-db (<secret-name>)
  keys: POSTGRES_DB, POSTGRES_HOST, POSTGRES_PASSWORD, POSTGRES_PORT, POSTGRES_USER
```

## Deploy the app

The sample app connects and runs SELECT 1. It won't start until the database is bound.

```bash
c2a app create pg-hello -g https://github.com/clue2solve/pg-hello-py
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

```bash
c2a build list pg-hello
```

```text
Project: showrun-demo
                                     Builds
┏━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┓
┃ Image    ┃ Latest Build                         ┃ Status  ┃ Reason ┃ Build # ┃
┡━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━┩
│ pg-hello │ <account-id>-pg-hello-image-build-1  │ Success │ CONFIG │ 1       │
└──────────┴──────────────────────────────────────┴─────────┴────────┴─────────┘
```

## Bind the database

```bash
c2a daari secrets bind pg-hello $DB_SECRET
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

```bash
c2a app show pg-hello -f url
```

```text
https://pg-hello.showrun-demo.apps.clue2.app
```

```bash
curl $APP_URL/db-check
```

```text
{"ok":true,"dbTimestamp":"<timestamp>","host":"<db-host>","db":"<db-name>"}
```
