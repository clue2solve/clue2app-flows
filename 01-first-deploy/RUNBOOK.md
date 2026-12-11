# Sign in and deploy your first app

## Install the CLI

The Clue2App CLI is on PyPI. Here it goes into a fresh virtualenv; pipx install clue2app-cli works too.

```bash
pip install --quiet --upgrade clue2app-cli && c2a --version
```

```text
Clue2App CLI version 0.4.2
```

## Sign in

c2a login opens your browser. Sign in there and the CLI picks up the session.

```bash
c2a login
```

```text
🔐 Clue2App Login

Opening your browser for authentication...

If the browser didn't open to the sign-in page, click:
<your one-time sign-in link>

Waiting for authentication...
Please complete the authentication in your browser.

✅ Login successful!
   Logged in as: <you>
   Credentials saved for future use
```

```bash
c2a status
```

```text
Clue2App CLI Status

Authenticated as <email>
API Connection: OK
Active Project: showrun-demo (showrun-demo)

Config directory: ~/.c2a
```

## Pick a project

Apps live in projects. Select the one to deploy into.

```bash
c2a project use showrun-demo
```

```text
Active project set to: showrun-demo (showrun-demo)
```

## Check the code before you deploy

c2a analyze looks for a start command and a web entry point, the usual reasons a first deploy fails.

```bash
git clone --quiet --depth 1 https://github.com/clue2solve/c2a-test-app my-app && cd my-app && ls
```

```text
Procfile		README.md		app.py			requirements.txt
```

```bash
c2a analyze .
```

```text
Analyzing: ~/my-app

Detected: PYTHON (fastapi)
Procfile: ✓ web: uvicorn app:app --host 0.0.0.0 --port $PORT
Server:   ✓ app.py

✓ Ready to deploy
```

## Deploy it

No Dockerfile needed. The platform detects the language, builds an image and runs it.

```bash
c2a app create hello-showrun -g https://github.com/clue2solve/c2a-test-app -b main
```

```text
c2a app create hello-showrun -g https://github.com/clue2solve/c2a-test-app -b main

Application Deployment
========================================
  Project:     showrun-demo (showrun-demo)
  App Name:    hello-showrun
  Git URL:     https://github.com/clue2solve/c2a-test-app
  Branch:      main
  Port:        8080
  Size:        SMALL
========================================

Deploying via wizard-v3...

Deployment initiated!

Next steps:
  c2a build logs hello-showrun    # Monitor build progress
  c2a app list                 # See all apps
```

The first build takes two or three minutes.

_Wait until `c2a build list hello-showrun 2>/dev/null | grep -q Success || { sleep 5; false; }` succeeds._

```bash
c2a build list hello-showrun
```

```text
Project: showrun-demo
                                       Builds
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┓
┃ Image      ┃ Latest Build                           ┃ Status  ┃ Reason ┃ Build # ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━┩
│ hello-showrun │ <account-id>-hello-showrun-image-build-1  │ Success │ CONFIG │ 1       │
└────────────┴────────────────────────────────────────┴─────────┴────────┴─────────┘
```

## Open it

_Wait until `curl -sf "$(c2a app show hello-showrun -f url)/health" >/dev/null || { sleep 5; false; }` succeeds._

```bash
APP_URL=$(c2a app show hello-showrun -f url) && echo "$APP_URL"
```

```text
https://hello-showrun.showrun-demo.apps.clue2.app
```

```bash
curl -s "$APP_URL/health"; echo
```

```text
{"status":"ok","app":"c2a-test-app"}
```

## Read the logs

```bash
c2a app logs hello-showrun -n 20
```

```text
Fetching logs for: hello-showrun
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
```

```bash
c2a app list
```

```text
Project: showrun-demo
                                  Applications
┏━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━┓
┃ App          ┃ Namespace    ┃ Git Source              ┃ Build Status ┃ Builds ┃
┡━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━┩
│ day2-1211    │ showrun-demo │ clue2solve/c2a-test-app │ Ready        │ 1      │
│ dom-1211     │ showrun-demo │ clue2solve/c2a-test-app │ Ready        │ 1      │
│ hello-showrun   │ showrun-demo │ clue2solve/c2a-test-app │ Ready        │ 1      │
│ hello-domain │ showrun-demo │ clue2solve/c2a-test-app │ Ready        │ 1      │
└──────────────┴──────────────┴─────────────────────────┴──────────────┴────────┘
```
