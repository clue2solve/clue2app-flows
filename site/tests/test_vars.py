"""{{var}} substitution, the showrun command and the customized YAML download."""

from __future__ import annotations

import yaml

from flowsite.catalog import Flow, Var
from flowsite import render

VARS = [
    Var("project", "", "showrun-demo", True),
    Var("app", "", "hello", True),
    Var("binding", "", "", True),
    Var("keep", "", "no", False),
]


def test_examples_by_default():
    assert render.substitute("c2a app create {{app}} -p {{ project }}", VARS) == "c2a app create hello -p showrun-demo"


def test_typed_values_win():
    out = render.substitute("c2a app create {{app}} -p {{project}}", VARS, {"app": "my-api", "project": "acme"})
    assert out == "c2a app create my-api -p acme"


def test_required_without_value_is_a_placeholder():
    assert render.substitute("bind {{binding}}", VARS) == "bind <binding>"
    assert render.substitute("use {{project}}", VARS, {"project": ""}) == "use <project>"
    # optional var cleared: falls back to the example
    assert render.substitute("keep={{keep}}", VARS, {"keep": ""}) == "keep=no"


def test_unknown_vars_are_left_alone():
    assert render.substitute("echo {{nope}} {{app}}", VARS) == "echo {{nope}} hello"


def test_segments_mark_kinds():
    segs = render.segments("{{app}} {{binding}} {{project}}", VARS, {"app": "mine", "project": "showrun-demo"})
    kinds = [(name, kind) for _, name, kind in segs if name]
    assert kinds == [("app", "user"), ("binding", "missing"), ("project", "example")]


def test_html_escapes_text_and_values():
    html = str(render.template_html("echo '<b>' {{app}}", [Var("app", "", "<i>x</i>", True)]))
    assert "<b>" not in html and "&lt;b&gt;" in html
    assert '<span class="v" data-var="app" data-kind="example">&lt;i&gt;x&lt;/i&gt;</span>' in html


def _flow(yaml_text: str, variables) -> Flow:
    return Flow(id="demo", order=0, source="demo/flow.yaml", available=True, yaml_text=yaml_text, vars=list(variables))


def test_showrun_command_quotes_values():
    f = _flow("", VARS)
    cmd = render.showrun_command("play", f, {"app": "my app", "project": "it's"})
    assert cmd.startswith("showrun play demo.yaml --keep \\\n    -v project='it'\\''s'")
    assert "-v app='my app'" in cmd and "-v binding=<binding>" in cmd and "-v keep=no" in cmd
    short = _flow("", VARS[:1])
    assert render.showrun_command("check", short) == "showrun check demo.yaml -v project=showrun-demo"


def test_customized_yaml_keeps_structure_and_comments():
    src = (
        "# header comment\n"
        "title: Demo\n"
        "vars:\n"
        "  project: showrun-demo\n"
        "  # a comment inside vars\n"
        "  app: 'hello'   # the app name\n"
        "  binding: \"\"\n"
        "  keep: 'no'\n"
        "steps:\n"
        "- run: c2a app create {{app}}\n"
        "  note: 'project: not-touched'\n"
    )
    f = _flow(src, VARS)
    out = render.customize_yaml(f, {"project": "acme", "app": "true", "binding": "b-1"}, "https://flows.example")
    assert out.startswith("# Customized from https://flows.example/flows/demo\n")
    doc = yaml.safe_load(out)
    assert doc["vars"] == {"project": "acme", "app": "true", "binding": "b-1", "keep": "no"}
    assert isinstance(doc["vars"]["app"], str)  # "true" stays a string
    assert "app: \"true\"  # the app name" in out
    assert "# a comment inside vars" in out
    assert doc["steps"][0]["run"] == "c2a app create {{app}}"


def test_customized_yaml_blank_for_missing_required():
    f = _flow("vars:\n  binding: ''\nsteps: []\n", [Var("binding", "", "", True)])
    doc = yaml.safe_load(render.customize_yaml(f, {}, ""))
    assert doc["vars"]["binding"] == ""


def test_customized_yaml_without_vars_block():
    f = _flow("title: x\nsteps: []\n", [])
    assert render.customize_yaml(f, {}, "").endswith("title: x\nsteps: []\n")
