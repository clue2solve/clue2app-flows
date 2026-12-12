# Day-2 operations on a running app

## Is it up?

```bash
c2a app show hello-day2 -f url
```

```text
https://hello-day2.showrun-demo.apps.clue2.app
```

```bash
curl $APP_URL/health
```

```text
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
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET / HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
INFO:     <private-ip>:0 - "GET /version HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /tools HTTP/1.1" 404 Not Found
INFO:     <private-ip>:0 - "GET /health HTTP/1.1" 200 OK
```

## Builds

Every deploy is a build. List them, then read the end of the latest build's log.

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

```bash
c2a build logs hello-day2 -n 3
```

```text
Fetching build logs for: hello-day2
Namespace: showrun-demo

===== completion =====
Build successful
```

## Environment variables

Set a runtime variable; the app rolls to a new revision that sees it.

```bash
c2a env set hello-day2 GREETING=hello
```

```text

Setting environment variables on hello-day2
  GREETING=hello

✓ Environment variables updated
New revision will be deployed automatically
```

```bash
c2a env list hello-day2
```

```text

Environment Variables: hello-day2
Project: showrun-demo (showrun-demo)

┏━━━━━━━━━━┳━━━━━━━┓
┃ Name     ┃ Value ┃
┡━━━━━━━━━━╇━━━━━━━┩
│ GREETING │ hello │
└──────────┴───────┘
```

## Rebuild without a code change

Rebuild picks up new base images and buildpacks.

```bash
c2a rebuild hello-day2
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

Restart rolls a new revision without rebuilding.

```bash
c2a restart hello-day2
```

```text
Restarting: hello-day2
Project: showrun-demo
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

```bash
c2a app delete hello-day2 --yes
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
