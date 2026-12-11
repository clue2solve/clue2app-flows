# Day-2 operations on a running app

## Is it up?

Start with the app's URL and its health check.

```bash
APP_URL=$(c2a app show hello-day2 -f url) && echo "$APP_URL" && curl -s "$APP_URL/health"; echo
```

```text
https://hello-day2.showrun-demo.apps.clue2.app
{"status":"ok","app":"c2a-test-app"}
```

## Runtime logs

```bash
c2a app logs hello-day2 -n 20
```

```text
Fetching logs for: hello-day2
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
```

## Builds

Every deploy is a build. List them, then read the latest build's log.

```bash
c2a build list hello-day2
```

```text
Project: showrun-demo
                                       Builds
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┓
┃ Image      ┃ Latest Build                           ┃ Status  ┃ Reason ┃ Build # ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━┩
│ hello-day2 │ <account-id>-hello-day2-image-build-1  │ Success │ CONFIG │ 1       │
└────────────┴────────────────────────────────────────┴─────────┴────────┴─────────┘
```

The full build log is long; the end tells you whether it worked.

```bash
c2a build logs hello-day2 | tail -n 3
```

```text

===== completion =====
Build successful
```

## Environment variables

Set a runtime variable; the app rolls to a new revision that sees it. (Scripted preview — see notes.)

```bash
c2a env set hello-day2 GREETING=hello-from-day2
```

```text

Setting environment variables on hello-day2
  GREETING=hello-from-day2

✓ Environment variables updated
New revision will be deployed automatically
```

```bash
c2a env list hello-day2
```

```text

Environment Variables: hello-day2
Project: showrun-demo (showrun-demo)

┏━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Name             ┃ Value                  ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━┩
│ GREETING         │ hello-from-day2        │
└──────────────────┴────────────────────────┘
```

## Rebuild without a code change

Rebuild picks up new base images and buildpacks. (Scripted preview — see notes.)

```bash
c2a rebuild hello-day2 -p showrun-demo
```

```text
Triggering rebuild for: hello-day2
Project: showrun-demo
============================================================
   API reports build #: 2
   API status: success

✅ New build scheduled: <account-id>-hello-day2-image-build-2 (4.2s ago)
```

## Restart

Restart rolls a new revision without rebuilding, useful after config changes or to wake a scaled-to-zero app.

```bash
c2a restart hello-day2
```

```text
Restarting: hello-day2
Project: showrun-demo
============================================================
Service restarted successfully!
```

_Wait until `curl -sf "$(c2a app show hello-day2 -f url)/health" >/dev/null || { sleep 5; false; }` succeeds._

```bash
curl -s "$APP_URL/health"; echo
```

```text
{"status":"ok","app":"c2a-test-app"}
```

## Delete

Delete shows exactly which app it resolved before it removes anything.

```bash
c2a app delete hello-day2 -p showrun-demo --yes
```

```text
About to delete:
  app       : hello-day2
  k8s name  : <account-id>-hello-day2-image
  project   : showrun-demo
  namespace : showrun-demo
  git       : https://github.com/clue2solve/c2a-test-app.git
Deleted hello-day2.
```
