# Deploy from a private GitHub repo

## Make a read-only token

In GitHub, create a fine-grained personal access token for just this repo with Contents: read-only, and export it as GITHUB_TOKEN. The platform only ever needs to clone.

## Store it in the project

The credential is stored as a project secret. Builds use it to clone; it never appears in the app.

```bash
c2a secrets create -n github-readonly -u your-github-user -p "$GITHUB_TOKEN"
```

```text
Creating git secret 'github-readonly' in project 'showrun-demo'...
Secret created successfully!
  Name:     github-readonly
  K8s Name: <secret-name>

Use this secret when deploying private repos:
  c2a deploy app myapp -g <private-repo> --git-secret <secret-name>
```

```bash
c2a secrets list
```

```text
Project: showrun-demo
                    Secrets
┏━━━━━━━━━━━━━━━━━┳━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃ Name            ┃ Type ┃ Username           ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━╇━━━━━━━━━━━━━━━━━━━━┩
│ github-readonly │ git  │ your-github-user  │
└─────────────────┴──────┴────────────────────┘
```

## Deploy with the secret

```bash
c2a app create private-hello -g https://github.com/your-org/your-private-repo -b main --private-repo --git-secret github-readonly
```

```text

Application Deployment
========================================
  Project:     showrun-demo (showrun-demo)
  App Name:    private-hello
  Git URL:     https://github.com/your-org/your-private-repo
  Branch:      main
  Port:        8080
  Size:        SMALL
  Git Access:  Private
========================================

Deploying via wizard-v3...

Deployment initiated!

Next steps:
  c2a build logs private-hello    # Monitor build progress
  c2a app list                 # See all apps
```

The build clones with the stored token.

_Wait until `c2a build list private-hello 2>/dev/null | grep -q Success || { sleep 5; false; }` succeeds._

```bash
c2a build list private-hello
```

```text
Project: showrun-demo
                                       Builds
┏━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┓
┃ Image         ┃ Latest Build                              ┃ Status  ┃ Reason ┃ Build # ┃
┡━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━┩
│ private-hello │ <account-id>-private-hello-image-build-1 │ Success │ CONFIG │ 1       │
└───────────────┴───────────────────────────────────────────┴─────────┴────────┴─────────┘
```

_Wait until `curl -sf "$(c2a app show private-hello -f url)/health" >/dev/null || { sleep 5; false; }` succeeds._

```bash
c2a app show private-hello -f url
```

```text
https://private-hello.showrun-demo.apps.clue2.app
```

## Rotating the token later

When the token expires, rotate it in place: c2a secrets update github-readonly ... and rebuild.
