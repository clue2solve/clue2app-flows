"""Load the flows in the repo into an in-memory catalog, once, at startup.

Source of truth is the repo itself, read in place (no copies):

  flows.json        when present it decides which flows exist, their order and metadata.
                    Same schema as the clue2app.ai docs sync (scripts/sync-cli-flows.js):
                    {"flows": [{"id", "flow", "cast", "title", "outcome", "status",
                                "recorded_at", "cli_version", "area", "vars": [...]}]}
  */flow.yaml       otherwise every top-level folder with a flow.yaml is a flow (folders starting
                    with "." or "_", and site/ and tools/, are skipped). The id is the folder name.
  <dir>/casts/<id>.cast   the replay, when there is one (or the manifest's "cast").

Every flow file, cast and manifest entry goes through the scrub gate (scrub.py). A flow that
fails is kept in the catalog as unavailable (its page says so, its files are not served); a cast
that fails is dropped and the flow is served without a replay. Failures are logged as file, line
and rule, never the matched text.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from . import scrub

log = logging.getLogger("flowsite")

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
VAR_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")
SKIP_DIRS = {"site", "tools", "node_modules", "casts"}
IDLE_TIME_LIMIT = 1.5  # seconds; the player uses the same value
STATUSES = ("recorded", "canned", "planned")
# showrun's capture sentinels; they sometimes leak into recorded_output.
SENTINEL_RE = re.compile(r"__SR_[0-9a-f]+_\d+_")

VAR_HINTS = {
    "project": "The clue2app project to work in",
    "app": "Your app's name (lowercase letters, digits and dashes)",
    "repo": "Git URL of your app's repository",
    "subdir": "Folder inside the repo that holds the app (leave as-is if the app is at the root)",
    "branch": "Git branch to build from",
    "instance": "Name for the LLM instance",
    "binding": "Binding to attach (the instance name followed by -binding)",
    "domain": "The domain you own",
    "base_domain": "The domain the label goes under",
    "custom_host": "The host name to give your app",
    "label": "The label (subdomain) to assign",
    "secret": "Name of the stored secret",
    "db_secret": "Name for the database's stored secret",
    "key_secret": "Name for the stored provider key",
    "support_token": "Your support MCP token from the console (Access, then Support MCP)",
    "scope": "Where Claude Code keeps the entry: user or project",
    "claude_home": "Home folder whose Claude Code settings are changed ($HOME to install for real)",
    "keep": "yes keeps what the flow creates; no removes it when the flow ends",
    "health_path": "Path the app answers on when it's up",
    "health_expect": "Text the health check should return",
    "python": "Python interpreter used for the CLI's virtualenv",
    "env_key": "Name of the environment variable to set",
    "env_value": "Value of the environment variable",
    "prompt_text": "What to ask the model",
    "max_tokens": "Longest answer, in tokens",
}

STATUS_LABELS = {
    "recorded": "Recorded run",
    "canned": "Scripted preview",
    "planned": "Coming soon",
    "unavailable": "Unavailable",
}

AREAS = ["Apps", "Daari services", "Domains", "AI assistants"]


@dataclass
class Var:
    name: str
    description: str
    example: str
    required: bool

    def as_json(self) -> Dict[str, Any]:
        return {"name": self.name, "description": self.description, "example": self.example,
                "required": self.required}


@dataclass
class Step:
    title: str = ""
    say: str = ""
    run: str = ""
    background: bool = False
    output: str = ""
    output_label: str = ""
    wait_for: str = ""
    retry: bool = False                                   # showrun re-runs it until it passes
    captures: List[str] = field(default_factory=list)     # shell variables it sets for later steps
    capture_cmd: str = ""                                 # the same step done by hand, when simple


@dataclass
class CastInfo:
    cols: int
    rows: int
    duration: float
    poster: float
    steps: int
    rendered_at: Optional[str]


@dataclass
class Flow:
    id: str
    order: int
    source: str  # flow file, relative to the repo root
    available: bool = False
    title: str = ""
    outcome: str = ""
    status: str = "planned"
    area: str = "Apps"
    recorded_at: Optional[str] = None
    cli_version: Optional[str] = None
    vars: List[Var] = field(default_factory=list)
    steps: List[Step] = field(default_factory=list)
    yaml_text: str = ""
    has_setup: bool = False
    cast_source: Optional[str] = None
    cast_text: Optional[str] = None
    cast: Optional[CastInfo] = None
    cast_withheld: bool = False  # a cast exists but failed the scrub gate (or didn't parse)

    @property
    def label(self) -> str:
        return re.sub(r"\s+[—-]\s+\d+\s+seconds?$", "", self.title, flags=re.I) or self.id

    @property
    def command_count(self) -> int:
        return sum(1 for s in self.steps if s.run)

    @property
    def display_status(self) -> str:
        return self.status if self.available else "unavailable"

    @property
    def yaml_file(self) -> str:
        return f"{self.id}.yaml"

    @property
    def area_slug(self) -> str:
        return slugify(self.area)


@dataclass
class Catalog:
    root: Path
    flows: List[Flow]
    source: str  # "flows.json" or "discovered"

    def get(self, flow_id: str) -> Optional[Flow]:
        for f in self.flows:
            if f.id == flow_id:
                return f
        return None

    @property
    def available(self) -> List[Flow]:
        return [f for f in self.flows if f.available]


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def humanize(name: str) -> str:
    s = re.sub(r"[_-]+", " ", name)
    return s[:1].upper() + s[1:]


# --------------------------------------------------------------------------- discovery


def _inside(root: Path, rel: str) -> Optional[Path]:
    """`rel` resolved under `root`, or None if it escapes it."""
    try:
        p = (root / rel).resolve()
        p.relative_to(root.resolve())
        return p
    except (ValueError, OSError):
        return None


def _read(p: Optional[Path]) -> Optional[str]:
    if p is None:
        return None
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _slug_for(rel: str) -> str:
    parts = [p for p in Path(rel).parts if not p.startswith("_")]
    base = re.sub(r"\.ya?ml$", "", parts.pop()) if parts else "flow"
    segs = parts if base == "flow" else parts + [base]
    return re.sub(r"[^a-z0-9-]+", "-", "-".join(segs).lower()).strip("-")


def _manifest_entries(root: Path) -> Optional[List[Dict[str, Any]]]:
    raw = _read(root / "flows.json")
    if raw is None:
        return None
    try:
        data = json.loads(raw)
        flows = data if isinstance(data, list) else data.get("flows")
        if not isinstance(flows, list):
            raise ValueError('expected {"flows": [...]}')
    except (ValueError, AttributeError) as e:
        log.error("flows.json is not usable (%s); discovering */flow.yaml instead", type(e).__name__)
        return None
    out = []
    for i, f in enumerate(flows):
        if not isinstance(f, dict):
            log.error("flows.json entry %d is not an object; skipped", i)
            continue
        fid = f.get("id") or f.get("slug") or f.get("name")
        rel = f.get("flow") or f.get("path") or f.get("file") or (f"{fid}/flow.yaml" if fid else None)
        if not rel:
            log.error("flows.json entry %d has no id or flow path; skipped", i)
            continue
        vars_ = f.get("vars")
        if isinstance(vars_, dict):
            vars_ = [{"name": k, **(v if isinstance(v, dict) else {"example": v})} for k, v in vars_.items()]
        out.append({**f, "id": str(fid) if fid else _slug_for(rel), "rel": str(rel), "vars": vars_,
                    "_manifest_text": json.dumps(f, ensure_ascii=False, indent=1)})
    return out


def _discover(root: Path) -> List[Dict[str, Any]]:
    out = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        if d.name.startswith((".", "_")) or d.name in SKIP_DIRS:
            continue
        if (d / "flow.yaml").is_file():
            out.append({"id": d.name.lower(), "rel": f"{d.name}/flow.yaml"})
    return out


# --------------------------------------------------------------------------- flow model


def _norm_steps(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    return [{"run": s} if isinstance(s, str) else (s if isinstance(s, dict) else {}) for s in raw]


def _text(v: Any) -> str:
    return "" if v is None else str(v)


def clean_output(text: str) -> str:
    """Output as a reader should see it: no colour codes, no showrun sentinels, no trailing space."""
    text = scrub.strip_ansi(text).replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in text.split("\n") if not SENTINEL_RE.search(ln)]
    return "\n".join(lines).rstrip()


def infer_status(steps: List[Dict[str, Any]]) -> str:
    runs = [s for s in steps if s.get("run") and not s.get("hidden")]
    if not runs:
        return "planned"
    if all(s.get("execute") is False for s in runs):
        return "canned"
    live = [s for s in runs if s.get("execute") is not False]
    if all(isinstance(s.get("recorded_output"), str) for s in live):
        return "recorded"
    return "planned"


def infer_outcome(raw_yaml: str, title: str) -> str:
    first = next((ln for ln in raw_yaml.split("\n") if ln.startswith("#")), "")
    first = re.sub(r"^#\s*", "", first).strip()
    if not first:
        return title
    quoted = re.search(r"[\"“]([^\"”]+)[\"”]", first)
    if quoted:
        return quoted.group(1).strip()
    s = re.sub(r"^(?:showrun\s+)?flow\s*[\w.-]*\s*(?:\([^)]*\))?\s*[—:-]+\s*", "", first, flags=re.I)
    s = re.sub(r"\s*\([^)]*\)\s*\.?$", "", s).strip()
    if not s:
        return title
    s = s[:1].upper() + s[1:]
    return s if s[-1] in ".!?" else s + "."


def infer_area(fid: str, steps: List[Dict[str, Any]]) -> str:
    cmds = " ".join(_text(s.get("run")) for s in steps if not s.get("hidden"))
    if re.search(r"\bc2a\s+mcp\b", cmds) or "mcp" in fid:
        return "AI assistants"
    if re.search(r"\bc2a\s+domains?\b", cmds) or "domain" in fid:
        return "Domains"
    if re.search(r"\bc2a\s+(?:llm|daari)\b", cmds) or "daari" in fid:
        return "Daari services"
    return "Apps"


def _uses_var(text: Any, name: str) -> bool:
    return isinstance(text, str) and re.search(r"\{\{\s*" + re.escape(name) + r"\s*\}\}", text) is not None


def infer_vars(doc: Dict[str, Any], steps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    vars_ = doc.get("vars") if isinstance(doc.get("vars"), dict) else {}
    out = []
    for name, ex in vars_.items():
        out.append({
            "name": str(name),
            "example": _text(ex),
            "required": any(not s.get("hidden") and _uses_var(s.get("run"), str(name)) for s in steps),
        })
    return out


def cast_info(raw: str) -> CastInfo:
    """Size, length, step marks and a poster time from an asciicast v2 or v3 file."""
    lines = [ln for ln in raw.split("\n") if ln.strip()]
    header = json.loads(lines[0])
    v3 = header.get("version") == 3
    term = header.get("term") or {}
    cols = int(term.get("cols") or header.get("width") or 100)
    rows = int(term.get("rows") or header.get("height") or 30)
    t = last = last_output = 0.0
    markers: List[Tuple[float, int]] = []  # (time of the last output, printable chars so far) per marker
    shown = 0
    abs_t = 0.0
    for line in lines[1:]:
        ev = json.loads(line)
        if not isinstance(ev, list) or len(ev) < 2:
            continue
        stamp = float(ev[0])
        abs_t = abs_t + stamp if v3 else stamp
        t += min(max(abs_t - last, 0.0), IDLE_TIME_LIMIT)
        last = abs_t
        if ev[1] == "m":
            markers.append((last_output, shown))
        elif ev[1] == "o":
            last_output = t
            shown += len(re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\s", "", str(ev[2]) if len(ev) > 2 else ""))
    # Poster: the end of the first step that put something worth seeing on screen (hidden setup
    # steps print nothing, and a blank poster reads as "no replay").
    poster = next((m for m, n in markers[1:] if n >= 400), None)
    if poster is None:
        poster = markers[-1][0] if markers else min(3.0, t)
    ts = header.get("timestamp")
    rendered = None
    if isinstance(ts, (int, float)):
        import datetime as _dt

        rendered = _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).date().isoformat()
    return CastInfo(cols=cols, rows=rows, duration=round(t, 1), poster=int(poster * 100) / 100,
                    steps=len(markers), rendered_at=rendered)


def _build_steps(steps: List[Dict[str, Any]]) -> List[Step]:
    out = []
    for s in steps:
        if s.get("hidden"):
            continue
        st = Step(title=_text(s.get("title")).strip(), say=_text(s.get("say")).strip(),
                  run=_text(s.get("run")).rstrip(), background=bool(s.get("background")),
                  wait_for=_text(s.get("wait_for")).strip(), retry=bool(s.get("retry")))
        cap = s.get("capture")
        st.captures = [cap] if isinstance(cap, str) else [str(k) for k in cap] if isinstance(cap, dict) else []
        if isinstance(cap, str) and st.run and "\n" not in st.run:
            st.capture_cmd = f"{cap}=$({st.run})"
        if st.run:
            canned = s.get("execute") is False
            sample = s.get("output") if canned else s.get("recorded_output")
            if isinstance(sample, str) and sample.strip():
                st.output = clean_output(sample)
                st.output_label = "Sample output" if canned else "Recorded output"
        if st.title or st.say or st.run or st.wait_for:
            out.append(st)
    return out


def _load_one(root: Path, entry: Dict[str, Any], order: int) -> Optional[Flow]:
    fid = entry["id"]
    if not ID_RE.match(fid):
        log.error("flow entry %d: id is not URL-safe (lowercase letters, digits, . _ -); skipped", order)
        return None
    rel = entry["rel"].replace("\\", "/")
    flow = Flow(id=fid, order=order, source=rel)

    # Manifest metadata is shown on the page too, so it goes through the gate as well.
    manifest_text = entry.get("_manifest_text")
    if manifest_text:
        hits = scrub.scan(f"flows.json[{fid}]", manifest_text)
        if hits:
            for h in hits:
                log.error("scrub gate: flow %s withheld: %s", fid, h)
            return flow

    path = _inside(root, rel)
    if path is None:
        log.error("flow %s: flow path is outside the repo; marked unavailable", fid)
        return flow
    raw = _read(path)
    if raw is None:
        log.error("flow %s: flow file %s is missing or unreadable; marked unavailable", fid, rel)
        return flow
    hits = scrub.scan(rel, raw)
    if hits:
        for h in hits:
            log.error("scrub gate: flow %s withheld: %s", fid, h)
        return flow
    try:
        doc = yaml.safe_load(raw)
    except yaml.YAMLError:
        log.error("flow %s: %s is not valid YAML; marked unavailable", fid, rel)
        return flow
    if not isinstance(doc, dict) or not isinstance(doc.get("steps"), list):
        log.error("flow %s: %s has no steps: list; marked unavailable", fid, rel)
        return flow

    raw_steps = _norm_steps(doc.get("steps"))
    flow.yaml_text = raw
    flow.title = _text(entry.get("title") or doc.get("title") or fid).strip()
    flow.outcome = _text(entry.get("outcome")).strip() or infer_outcome(raw, flow.title)
    status = _text(entry.get("status")) or infer_status(raw_steps)
    if status not in STATUSES:
        log.warning("flow %s: unknown status %r, shown as planned", fid, status[:20])
        status = "planned"
    flow.status = status
    area = _text(entry.get("area")).strip()
    flow.area = area if area else infer_area(fid, raw_steps)
    flow.recorded_at = _text(entry.get("recorded_at")) or None
    flow.cli_version = _text(entry.get("cli_version")) or None
    flow.has_setup = isinstance(doc.get("setup"), list) and bool(doc.get("setup"))
    flow.steps = _build_steps(raw_steps)
    doc_vars = doc.get("vars") if isinstance(doc.get("vars"), dict) else {}
    var_src = entry.get("vars") if isinstance(entry.get("vars"), list) else infer_vars(doc, raw_steps)
    for v in var_src:
        if not isinstance(v, dict) or not v.get("name"):
            continue
        name = str(v["name"])
        ex = v.get("example")
        flow.vars.append(Var(
            name=name,
            description=_text(v.get("description")) or VAR_HINTS.get(name) or humanize(name),
            example=_text(doc_vars.get(name)) if ex is None else _text(ex),
            required=bool(v.get("required")),
        ))

    # The replay.
    cast_rel = entry.get("cast")
    if not cast_rel:
        d = Path(rel).parent
        base = re.sub(r"\.ya?ml$", "", Path(rel).name)
        for cand in dict.fromkeys([fid, d.name if base == "flow" else base]):
            if (root / d / "casts" / f"{cand}.cast").is_file():
                cast_rel = str(d / "casts" / f"{cand}.cast")
                break
    if cast_rel:
        cast_rel = str(cast_rel).replace("\\", "/")
        cast_raw = _read(_inside(root, cast_rel))
        if cast_raw is None:
            log.error("flow %s: cast %s is missing or unreadable; served without a replay", fid, cast_rel)
            flow.cast_withheld = True
        else:
            try:
                visible = scrub.cast_visible_text(cast_raw)
                info = cast_info(cast_raw)
            except (ValueError, TypeError, KeyError, IndexError):
                log.error("flow %s: cast %s is not a valid asciicast; served without a replay", fid, cast_rel)
                flow.cast_withheld = True
            else:
                hits = scrub.scan(f"{cast_rel} (decoded)", visible)
                if hits:
                    for h in hits:
                        log.error("scrub gate: replay for flow %s withheld: %s", fid, h)
                    flow.cast_withheld = True
                else:
                    flow.cast_source, flow.cast_text, flow.cast = cast_rel, cast_raw, info
    flow.available = True
    return flow


def load_catalog(root: Path) -> Catalog:
    root = Path(root)
    entries = _manifest_entries(root)
    source = "flows.json"
    if entries is None:
        entries, source = _discover(root), "discovered"
    flows: List[Flow] = []
    seen = set()
    for i, e in enumerate(entries):
        if e["id"] in seen:
            log.error("flow entry %d: duplicate id; skipped", i)
            continue
        seen.add(e["id"])
        f = _load_one(root, e, i)
        if f is not None:
            flows.append(f)
    ok = [f for f in flows if f.available]
    log.info(
        "catalog: %d flow(s) from %s in %s: %d served, %d unavailable, %d with a replay, %d replay(s) withheld",
        len(flows), source, root, len(ok), len(flows) - len(ok),
        sum(1 for f in ok if f.cast), sum(1 for f in ok if f.cast_withheld),
    )
    return Catalog(root=root, flows=flows, source=source)
