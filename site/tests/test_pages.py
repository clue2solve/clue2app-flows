"""Every page renders for every flow; raw files; 404s; /healthz; security headers."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from flowsite.app import create_app
from starlette.testclient import TestClient

from conftest import FLOW_IDS, UNAVAILABLE_IDS, make_repo
from flowsite.app import CSP, create_app

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_index_lists_every_flow(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    for fid in FLOW_IDS + UNAVAILABLE_IDS:
        assert f'href="/flows/{fid}"' in r.text
    assert "Ship an app from Git and get a live URL." in r.text
    assert "Recorded run" in r.text and "Scripted preview" in r.text and "Coming soon" in r.text
    assert r.text.count("chip-unavailable") == len(UNAVAILABLE_IDS)


@pytest.mark.parametrize("fid", FLOW_IDS)
@pytest.mark.parametrize("view", [None, "commands", "showrun", "replay", "bogus"])
def test_flow_page_renders(client, fid, view):
    r = client.get(f"/flows/{fid}" + (f"?view={view}" if view else ""))
    assert r.status_code == 200
    html = r.text
    assert "Use this flow for your app" in html
    for tab in ("CLI commands", "Run with showrun", "Recorded run"):
        assert tab in html
    has_replay = f'href="/flows/{fid}/cast"' in html
    default = "replay" if has_replay else "commands"  # the replay leads when there is one
    selected = view if view in ("commands", "showrun", "replay") else default
    assert re.search(rf'id="tab-{selected}"[^>]*aria-selected="true"', html)
    assert re.search(rf'id="panel-{selected}"[^>]*tabindex="0">', html)  # not hidden
    data = json.loads(re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', html, re.S).group(1))
    assert data["id"] == fid and data["yamlFile"] == f"{fid}.yaml"


def test_flow_page_content(client):
    html = client.get("/flows/01-first-deploy").text
    assert "Ship an app from Git and get a live URL." in html
    # vars from the manifest, required marked
    assert 'id="var-project"' in html and 'id="var-keep"' in html
    assert html.count('class="req"') == 3
    # commands rendered with example values wrapped for live substitution
    assert '<span class="v" data-var="project" data-kind="example">showrun-demo</span>' in html
    # hidden steps are not shown, wait_for is
    commands = html.split('id="panel-commands"')[1].split('id="panel-showrun"')[0]
    assert "mktemp" not in commands
    assert "Wait until this succeeds" in html
    # recorded output is cleaned: no colour codes, no showrun sentinels
    assert "Deployment initiated!" in commands and "\\x1b" not in commands and "__SR_" not in commands
    assert "Recorded output" in html
    # replay with honest label
    assert 'data-src="/flows/01-first-deploy/cast"' in html
    assert "A real run, recorded 2026-12-07 with <code>c2a</code> 0.4.2" in html
    assert "asciinema-player@3.17.0" in html and 'integrity="sha384-' in html
    # showrun command with every var
    assert "showrun play 01-first-deploy.yaml" in html


def test_canned_and_planned_labels(client):
    canned = client.get("/flows/02-bind").text
    assert "Scripted preview" in canned and "Sample output" in canned
    assert "not a recording of a live run" in canned  # replay note
    planned = client.get("/flows/03-domains").text
    assert "Not recorded yet" in planned and "No replay yet" in planned
    assert "asciinema-player.min.js" not in planned  # no player without a cast


def test_user_text_is_escaped(client):
    html = client.get("/flows/03-domains").text
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    idx = client.get("/").text
    assert "<script>alert(1)</script>" not in idx


def test_page_data_cannot_break_out_of_script(client):
    html = client.get("/flows/03-domains").text
    blob = re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', html, re.S).group(1)
    assert "<" not in blob and json.loads(blob)["yaml"].startswith("title: Custom domains <script>")


def test_query_params_are_not_reflected(client):
    r = client.get('/?status="><script>x</script>&area=<b>')
    assert r.status_code == 200 and "<script>x</script>" not in r.text and "<b>" not in r.text
    r = client.get('/flows/02-bind?view="><img src=x onerror=alert(1)>')
    assert r.status_code == 200 and "onerror" not in r.text


def test_filters(client):
    r = client.get("/?status=canned")
    assert 'href="/flows/02-bind"' in r.text
    assert 'href="/flows/01-first-deploy"' not in r.text
    r = client.get("/?area=daari-services")
    assert 'href="/flows/02-bind"' in r.text and 'href="/flows/03-domains"' not in r.text
    r = client.get("/?status=recorded&area=domains")
    assert "No flows match these filters" in r.text
    r = client.get("/?status=nonsense")  # unknown values are ignored
    assert 'href="/flows/03-domains"' in r.text


def test_raw_files(client, flows_repo):
    r = client.get("/flows/01-first-deploy/flow.yaml")
    assert r.status_code == 200
    assert r.text == (flows_repo / "01-first-deploy/flow.yaml").read_text()
    assert r.headers["content-type"].startswith("text/plain")
    r = client.get("/flows/01-first-deploy/cast")
    assert r.status_code == 200
    assert r.text == (flows_repo / "01-first-deploy/casts/01-first-deploy.cast").read_text()
    assert r.headers["content-type"] == "application/x-asciicast"
    assert client.head("/flows/01-first-deploy/cast").status_code == 200


@pytest.mark.parametrize("path", [
    "/nope",
    "/flows/does-not-exist",
    "/flows/does-not-exist/flow.yaml",
    "/flows/does-not-exist/cast",
    "/flows/03-domains/cast",          # flow without a replay
    "/flows/UPPER",                    # not a valid id
    "/flows/..%2f..%2fetc%2fpasswd",
    "/flows/01-first-deploy/flow.yaml/x",
    "/static/nope.css",
])
def test_404s(client, path):
    r = client.get(path)
    assert r.status_code == 404
    assert "content-security-policy" in r.headers


def test_404_page_is_friendly(client):
    r = client.get("/flows/does-not-exist")
    assert "We couldn't find that page" in r.text and 'href="/"' in r.text


def test_flows_root_redirects(client):
    r = client.get("/flows", follow_redirects=False)
    assert r.status_code == 308 and r.headers["location"] == "/"


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "flows": len(FLOW_IDS), "unavailable": len(UNAVAILABLE_IDS), "replays": 2}
    assert r.headers["cache-control"] == "no-store"


def test_security_headers(client):
    for path in ("/", "/flows/01-first-deploy", "/static/site.css", "/healthz"):
        h = client.get(path).headers
        assert h["content-security-policy"] == CSP
        assert h["x-content-type-options"] == "nosniff"
        assert h["x-frame-options"] == "DENY"
        assert h["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "'unsafe-inline'" not in CSP and "'unsafe-eval'" not in CSP
    assert "https://cdn.jsdelivr.net/npm/asciinema-player@3.17.0/dist/bundle/" in CSP


def test_no_inline_scripts_or_styles(client):
    for path in ["/"] + [f"/flows/{f}" for f in FLOW_IDS]:
        html = client.get(path).text
        for tag in re.findall(r"<script\b[^>]*>", html):
            assert "src=" in tag or 'type="application/json"' in tag, tag
        assert " style=" not in html and "<style" not in html
        assert not re.search(r"\son[a-z]+=", html)


def test_discovery_without_manifest(tmp_path):
    repo = make_repo(tmp_path / "repo", manifest=False)
    c = TestClient(create_app(repo))
    ids = [f.id for f in c.app.catalog.flows]
    assert ids == ["01-first-deploy", "02-bind", "03-domains", "04-leaky", "05-leaky-cast"]
    assert c.get("/flows/02-bind").status_code == 200
    # inferred from the YAML when there's no manifest
    f = c.app.catalog.get("01-first-deploy")
    assert f.outcome == "Sign in and deploy your first app."
    assert f.status == "recorded"
    assert [v.name for v in f.vars if v.required] == ["project", "app", "repo"]
    assert c.app.catalog.get("02-bind").outcome == "Bind a Daari LLM instance to an app."
    assert c.app.catalog.get("02-bind").area == "Daari services"


def test_empty_repo(tmp_path):
    (tmp_path / "empty").mkdir()
    c = TestClient(create_app(tmp_path / "empty"))
    r = c.get("/")
    assert r.status_code == 200 and "No flows published yet" in r.text
    assert c.get("/healthz").json()["flows"] == 0


def test_broken_manifest_falls_back_to_discovery(tmp_path):
    repo = make_repo(tmp_path / "repo", manifest=False)
    (repo / "flows.json").write_text("{not json")
    c = TestClient(create_app(repo))
    assert c.app.catalog.source == "discovered"
    assert c.get("/flows/01-first-deploy").status_code == 200


def _real_dirs():
    dirs = [REPO_ROOT]
    if os.environ.get("FLOWS_DIR"):
        dirs.append(Path(os.environ["FLOWS_DIR"]))
    return dirs


@pytest.mark.parametrize("root", _real_dirs(), ids=lambda p: p.name or "repo")
def test_real_flows_render(root):
    """Every flow in this repo (and in $FLOWS_DIR, if set) renders, with its raw files."""
    c = TestClient(create_app(root))
    assert c.get("/").status_code == 200
    for f in c.app.catalog.flows:
        page = c.get(f"/flows/{f.id}")
        assert page.status_code == (200 if f.available else 503), f.id
        if not f.available:
            continue
        for view in ("showrun", "replay"):
            assert c.get(f"/flows/{f.id}?view={view}").status_code == 200
        assert c.get(f"/flows/{f.id}/flow.yaml").status_code == 200
        assert c.get(f"/flows/{f.id}/cast").status_code == (200 if f.cast else 404)


def test_retry_and_capture_hints():
    from starlette.testclient import TestClient
    page = TestClient(create_app(REPO_ROOT)).get("/flows/01-first-deploy?view=commands").text
    assert "Run it again until it shows the result below" in page
    assert "The next commands use this as <code>$APP_URL</code>" in page
    assert "APP_URL=$(c2a app show" in page
