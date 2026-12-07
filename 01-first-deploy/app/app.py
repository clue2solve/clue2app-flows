from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI()


@app.get("/", response_class=HTMLResponse)
def root():
    return """
    <!doctype html>
    <html>
    <head><title>c2a-test-app</title></head>
    <body style="font-family: system-ui; max-width: 600px; margin: 4rem auto; padding: 1rem;">
      <h1>Hello and welcome!</h1>
      <p>This is <code>c2a-test-app</code> — a deployment test for clue2app.</p>
      <p><a href="/health">/health</a></p>
    </body>
    </html>
    """


@app.get("/health")
def health():
    return {"status": "ok", "app": "c2a-test-app"}
