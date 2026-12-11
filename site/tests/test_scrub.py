"""The scrub gate: leaky flows and casts are not served, and the leak never reaches the logs."""

from __future__ import annotations

import logging

import pytest
from starlette.testclient import TestClient

from conftest import FAKE_EMAIL, FAKE_GH_TOKEN, make_repo
from flowsite import scrub
from flowsite.app import create_app


def test_leaky_flow_is_unavailable(client):
    r = client.get("/flows/04-leaky")
    assert r.status_code == 503
    assert "isn't available right now" in r.text
    assert FAKE_GH_TOKEN not in r.text and "Leaky flow" not in r.text
    assert client.get("/flows/04-leaky/flow.yaml").status_code == 404
    assert client.get("/flows/04-leaky/cast").status_code == 404
    idx = client.get("/").text
    assert FAKE_GH_TOKEN not in idx and "Leaky flow" not in idx


def test_leaky_cast_is_withheld_but_flow_is_served(client):
    r = client.get("/flows/05-leaky-cast?view=replay")
    assert r.status_code == 200
    assert "Replay unavailable" in r.text
    assert "data-src=" not in r.text
    assert FAKE_EMAIL not in r.text
    assert client.get("/flows/05-leaky-cast/cast").status_code == 404
    assert client.get("/flows/05-leaky-cast/flow.yaml").status_code == 200


def test_failures_are_logged_without_the_matched_text(tmp_path, caplog):
    repo = make_repo(tmp_path / "repo")
    with caplog.at_level(logging.INFO, logger="flowsite"):
        create_app(repo)
    text = caplog.text
    assert "scrub gate: flow 04-leaky withheld: 04-leaky/flow.yaml:5 GitHub token" in text
    assert "scrub gate: replay for flow 05-leaky-cast withheld" in text and "email address" in text
    assert FAKE_GH_TOKEN not in text and FAKE_EMAIL not in text
    assert FAKE_GH_TOKEN[:8] not in text  # not even a prefix
    assert "06-missing" in text and "07-escape" in text


def test_leak_in_manifest_metadata_withholds_the_flow(tmp_path):
    repo = make_repo(tmp_path / "repo", manifest=False)
    (repo / "flows.json").write_text(
        '{"flows": [{"id": "01-first-deploy", "outcome": "Ask ' + FAKE_EMAIL + ' for access"}]}')
    c = TestClient(create_app(repo))
    assert c.get("/flows/01-first-deploy").status_code == 503
    assert FAKE_EMAIL not in c.get("/").text


# A fake-leak fixture: one line per rule. Values are assembled so none is committed whole.
FAKE_LEAKS = {
    "JWT": "eyJ" + "hbGciOiJIUzI1" + "." + "eyJzdWIiOiIxMjM0" + "." + "c2lnbmF0dXJl",
    "CLI login URL": "https://console.example.net/cli-login?code=" + "abc123",
    "GitHub token": FAKE_GH_TOKEN,
    "clue2app support token": "c2a-support-" + "q8Zr4kT2mN7xB1",
    "API key": "sk-" + "ant-" + "x" * 24,
    "AWS access key": "AKIA" + "IOSFODNN7EXAMPLE",
    "Slack token": "xoxb-" + "1234567890-abc",
    "Google API key": "AIza" + "S" * 35,
    "Bearer token": "Authorization: Bearer " + "abcdefghij0123456789xyz",
    "secret assignment": "password=" + "Hunter2Hunter2Hunter2",
    "email address": FAKE_EMAIL,
    "AWS account ID": "account 123456" + "789012 here",
    "ARN": "arn:" + "aws:iam::role/x",
    "private key": "-----BEGIN RSA " + "PRIVATE KEY-----",
    "connection string": "postgres" + "://user:pw@db.internal:5432/app",
}


@pytest.mark.parametrize("rule", sorted(FAKE_LEAKS))
def test_each_rule_trips(rule):
    hits = scrub.scan("leaks.txt", "line one\n" + FAKE_LEAKS[rule] + "\n")
    assert rule in {h.rule for h in hits}
    assert all(h.line == 2 for h in hits if h.rule == rule)
    assert all(FAKE_LEAKS[rule] not in str(h) for h in hits)


@pytest.mark.parametrize("text", [
    "c2a mcp install support --token c2a-support-REPLACE-ME",
    "git clone git@github.com:clue2solve/clue2app-flows.git",
    "contact: team@example.com",
    "binding secret: chat-llm-binding",
    "token: {{support_token}}",
    "password: <your password>",
    "c2a daari secrets bind {{app}} <secret-name>",
    "Version 0.4.2 built 2026-12-07 in 17.8s",
])
def test_known_safe_text_passes(text):
    assert scrub.scan("ok.txt", text) == []


def test_cast_text_is_decoded_before_scanning():
    raw = '{"version": 2, "width": 80, "height": 20}\n[0.1, "o", "user: \\u001b[1m' + FAKE_EMAIL + '\\u001b[0m"]\n'
    assert FAKE_EMAIL in scrub.cast_visible_text(raw)
    assert [h.rule for h in scrub.scan("c.cast", scrub.cast_visible_text(raw))] == ["email address"]
