"""{{var}} substitution, shared by the server render and (mirrored) static/flow.js.

The server renders every flow with the example values, wrapping each var in
<span class="v" data-var="name" data-kind="example|missing">. flow.js swaps in what the reader
types. Both sides follow the same rules:

  - a typed value wins;
  - otherwise a required var with no example shows as a <name> placeholder ("missing");
  - otherwise the example.
"""

from __future__ import annotations

import json
import re
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from markupsafe import Markup, escape

from .catalog import VAR_RE, Flow, Var

Segment = Tuple[str, Optional[str], str]  # (text, var name or None, kind)


def effective(v: Var, values: Mapping[str, str]) -> Tuple[str, str]:
    typed = values.get(v.name)
    if typed:
        return typed, ("example" if typed == v.example else "user")
    if v.required and not v.example:
        return f"<{v.name}>", "missing"
    if v.required and typed == "":
        return f"<{v.name}>", "missing"
    return v.example, "example"


def segments(template: str, variables: Sequence[Var], values: Optional[Mapping[str, str]] = None) -> List[Segment]:
    values = values or {}
    by_name = {v.name: v for v in variables}
    out: List[Segment] = []
    last = 0
    for m in VAR_RE.finditer(template):
        if m.start() > last:
            out.append((template[last:m.start()], None, "text"))
        v = by_name.get(m.group(1))
        if v is None:
            out.append((m.group(0), None, "text"))
        else:
            text, kind = effective(v, values)
            out.append((text, v.name, kind))
        last = m.end()
    if last < len(template):
        out.append((template[last:], None, "text"))
    return out


def substitute(template: str, variables: Sequence[Var], values: Optional[Mapping[str, str]] = None) -> str:
    return "".join(s[0] for s in segments(template, variables, values))


def to_html(segs: List[Segment]) -> Markup:
    parts = []
    for text, name, kind in segs:
        if name is None:
            parts.append(escape(text))
        else:
            parts.append(Markup('<span class="v" data-var="{}" data-kind="{}">{}</span>').format(name, kind, text))
    return Markup("").join(parts)


def template_html(template: str, variables: Sequence[Var]) -> Markup:
    return to_html(segments(template or "", variables))


_SAFE_SHELL = re.compile(r"^[A-Za-z0-9_./:@%+=,~-]+$")


def shell_quote(s: str) -> str:
    if s == "" or _SAFE_SHELL.match(s):
        return s
    if re.match(r"^<[A-Za-z0-9_]+>$", s):  # placeholder, left visible on purpose
        return s
    return "'" + s.replace("'", "'\\''") + "'"


def showrun_segments(verb: str, flow: Flow, values: Optional[Mapping[str, str]] = None) -> List[Segment]:
    values = values or {}
    # play: keep what the flow makes (it's your app); check: clean up afterwards.
    keep = " --keep" if verb == "play" else ""
    segs: List[Segment] = [(f"showrun {verb} {flow.yaml_file}{keep}", None, "text")]
    sep = " \\\n    -v " if len(flow.vars) > 2 else " -v "
    for v in flow.vars:
        text, kind = effective(v, values)
        segs.append((f"{sep}{v.name}=", None, "text"))
        segs.append((text if kind == "missing" else shell_quote(text), v.name, kind))
    return segs


def showrun_command(verb: str, flow: Flow, values: Optional[Mapping[str, str]] = None) -> str:
    return "".join(s[0] for s in showrun_segments(verb, flow, values))


_YAML_PLAIN = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_./@+-]*$")
_YAML_RESERVED = re.compile(r"^(true|false|yes|no|on|off|null|~|[-+]?\d[\d_.eE+-]*)$", re.I)


def yaml_scalar(s: str) -> str:
    return s if _YAML_PLAIN.match(s) and not _YAML_RESERVED.match(s) else json.dumps(s)


def customize_yaml(flow: Flow, values: Mapping[str, str], origin: str = "") -> str:
    """The flow file with `values` written into its top-level vars: block (mirrors flow.js)."""
    lines = flow.yaml_text.split("\n")
    start = next((i for i, ln in enumerate(lines) if re.match(r"^vars:\s*(#.*)?$", ln)), -1)
    chosen: Dict[str, str] = {}
    for v in flow.vars:
        text, kind = effective(v, values)
        chosen[v.name] = "" if kind == "missing" else text
    if start >= 0:
        for i in range(start + 1, len(lines)):
            line = lines[i]
            if line.strip() == "" or re.match(r"^\s+#", line):
                continue
            if not re.match(r"^\s", line):
                break
            m = re.match(r"^(\s+)([A-Za-z0-9_]+):(\s*)(.*)$", line)
            if not m or m.group(2) not in chosen:
                continue
            rest = m.group(4)
            quoted = re.match(r"^([\"'])(?:\\.|(?!\1).)*\1(.*)$", rest)
            tail = quoted.group(2) if quoted else rest
            h = re.search(r"\s#", tail)
            comment = "  " + tail[h.start():].lstrip() if h else ""
            lines[i] = f"{m.group(1)}{m.group(2)}: {yaml_scalar(chosen[m.group(2)])}{comment}"
    header = [
        f"# Customized from {origin}/flows/{flow.id}",
        f"# Your values are the defaults in vars: below. Run it with: showrun play {flow.yaml_file} --keep",
        "",
    ]
    return "\n".join(header) + "\n".join(lines)


def page_data_json(flow: Flow) -> Markup:
    """The data flow.js needs, safe to inline in <script type="application/json">."""
    data = {
        "id": flow.id,
        "yamlFile": flow.yaml_file,
        "yaml": flow.yaml_text,
        "vars": [v.as_json() for v in flow.vars],
    }
    s = json.dumps(data, ensure_ascii=False)
    s = s.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    s = s.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return Markup(s)
