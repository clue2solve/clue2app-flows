# Sign in and deploy your first app

## Install the CLI

```bash
pip install -q clue2app-cli
```

```bash
c2a version
```

```text
Clue2App CLI version 0.4.2
```

## Sign in

c2a login opens your browser. Sign in there and the CLI is ready.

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

## Pick a project

Apps live in projects.

```bash
c2a project use showrun-demo
```

```text
Active project set to: showrun-demo (showrun-demo)
```

## Deploy from Git

No Dockerfile and no YAML. The platform detects the language, builds an image and runs it.

```bash
c2a app create my-first-app -g https://github.com/clue2solve/c2a-test-app
```

```text
Application Deployment
========================================
  Project:     showrun-demo (showrun-demo)
  App Name:    my-first-app
  Git URL:     https://github.com/clue2solve/c2a-test-app
  Branch:      main
  Port:        8080
  Size:        SMALL
========================================

Deploying via wizard-v3...

Deployment initiated!

Next steps:
  c2a build logs my-first-app    # Monitor build progress
  c2a app list                 # See all apps
```

The first build takes two or three minutes.

```bash
c2a build list my-first-app
```

```text
Project: showrun-demo
                                         Builds
┏━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┓
┃ Image        ┃ Latest Build                             ┃ Status  ┃ Reason ┃ Build # ┃
┡━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━┩
│ my-first-app │ <account-id>-my-first-app-image-build-1  │ Success │ CONFIG │ 1       │
└──────────────┴──────────────────────────────────────────┴─────────┴────────┴─────────┘
```

## Open it

```bash
c2a app show my-first-app -f url
```

```text
https://my-first-app.showrun-demo.apps.clue2.app
```

```bash
curl $APP_URL/health
```

```text
{"status":"ok","app":"c2a-test-app"}
```

## Read the logs

```bash
c2a app logs my-first-app
```

```text
Fetching logs for: my-first-app
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
```
