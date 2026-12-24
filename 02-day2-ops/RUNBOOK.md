# Look after a running app

## Is it up?

```bash
c2a app show hello-app -f url
```

```text
https://hello-app.my-project.apps.clue2.app
```

```bash
curl $APP_URL/health
```

```text
{"status":"ok","app":"c2a-test-app"}
```

## Runtime logs

```bash
c2a app logs hello-app -n 20
```

```text
Fetching logs for: hello-app
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
```

## Builds

Every deploy is a build. This lists the app's builds and whether each one worked.

```bash
c2a build list hello-app
```

```text
Project: my-project
                                      Builds
┏━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┓
┃ Image     ┃ Latest Build                          ┃ Status  ┃ Reason ┃ Build # ┃
┡━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━┩
│ hello-app │ <account-id>-hello-app-image-build-1  │ Success │ CONFIG │ 1       │
└───────────┴───────────────────────────────────────┴─────────┴────────┴─────────┘
```

## Restart

Restart the app without building it again.

```bash
c2a restart hello-app
```

```text
Restarting: hello-app
Project: my-project
============================================================
Service restarted successfully!
```

```bash
curl $APP_URL/health
```

```text
{"status":"ok","app":"c2a-test-app"}
```

## Delete

This removes the app and its address for good. Skip this step if you want to keep the app.

```bash
c2a app delete hello-app --yes
```

```text
About to delete:
  app       : hello-app
  k8s name  : <account-id>-hello-app-image
  project   : my-project
  namespace : my-project
  git       : https://github.com/clue2solve/c2a-test-app.git
Deleted hello-app.
```
