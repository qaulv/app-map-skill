#!/usr/bin/env python3
"""App Map: keep one source of truth for every screen, flow and UI pattern in a mobile app.

Data lives in <map_dir>/areas/<area>.json (schema: reference/schema.md). Settings live in
app-map.config.json, found by walking up from the current directory (or --config).

  init           write a starter app-map.config.json and an empty area file
  build          merge area files into screens.json, features.json, flows.json, patterns.json
  check          coverage gate: every presented view type in code is mapped, ids unique,
                 required fields set; exit 1 on any gap
  summary        short per-area and per-pattern counts (what an orchestrator reads, not the JSON)
  baseline       freeze today's numbers into baseline.json ("before"); summary then shows deltas
  diff           screens whose source files changed since their captured_head
  capture        replay stored routes on a simulator (launch args, deep links) and save shots;
                 routes that need taps are written to capture-todo.json for a capture agent
  mark           set status captured + captured_head on screens a capture agent confirmed
  review         write a verdict review page (PASS / FAIL / SKIP / REVISE, comment, copy decisions)
  apply-verdicts fold the copied decisions JSON from the review page back into the area files

Stdlib only. Python 3.9+.
"""
import argparse
import collections
import datetime
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

CONFIG_NAME = "app-map.config.json"
REQUIRED = ["id", "name", "area", "kind", "view", "source", "entry", "status", "patterns", "job"]
DEFAULT_JOBS = ["header", "back", "container", "list_row", "empty_state", "loading", "error", "transition"]
ID_RE = re.compile(r"^[a-z]+-\d{3}-[a-z0-9-]+$")
VERDICTS = ("keep", "merge", "hide", "cut")

# SwiftUI defaults. Other stacks override opener_regex / screen_regex in the config.
DEFAULT_OPENER = (r"\.sheet\s*\(|\.fullScreenCover\s*\(|\.navigationDestination\s*\(|\.popover\s*\(|NavigationLink\s*[({]"
                  r"|\bTabView\s*[({]|\.tabItem\s*[({]|\bTab\s*\(")  # tab roots count as presented
DEFAULT_SCREEN = r"\b([A-Z]\w*(?:View|Sheet|Screen|Flow|Viewer|Picker|Editor|Hub|Page))\s*\("
DEFAULT_NOT_SCREENS = {"Text", "Image", "Label", "Group", "VStack", "HStack", "ZStack", "EmptyView", "AnyView",
                       "NavigationStack", "NavigationView", "ScrollView", "Color", "Button", "ForEach",
                       "Section", "SafariView", "ShareLink", "ActivityView", "ShareSheet", "ProgressView",
                       "ContentUnavailableView", "TabView"}
WINDOW = 700  # chars after an opener searched for destination types (covers switch / if bodies)
TYPE_RE = re.compile(r"\b([A-Z]\w*)")


# ---------- config and data ----------

def find_config(explicit):
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if not p.exists():
            sys.exit(f"config not found: {p}")
        return p
    cur = Path.cwd().resolve()
    for d in [cur, *cur.parents]:
        if (d / CONFIG_NAME).exists():
            return d / CONFIG_NAME
    sys.exit(f"no {CONFIG_NAME} here or above; run `app_map.py init` at the app repo root")


class Ctx:
    def __init__(self, cfg_path):
        self.cfg_path = cfg_path
        self.root = cfg_path.parent
        c = json.loads(cfg_path.read_text())
        self.cfg = c
        self.src = (self.root / c.get("source_root", ".")).resolve()
        self.map = (self.root / c.get("map_dir", "design/app-map")).resolve()
        self.shots = Path(os.path.expanduser(c.get("shots_dir", "~/app-map-shots"))).resolve()
        self.jobs = c.get("pattern_jobs", DEFAULT_JOBS)
        self.exclude = c.get("exclude", ["Debug/", "Preview"])
        self.ext = c.get("source_ext", ".swift")
        self.opener = re.compile(c.get("opener_regex", DEFAULT_OPENER))
        self.screenish = re.compile(c.get("screen_regex", DEFAULT_SCREEN))
        self.not_screens = DEFAULT_NOT_SCREENS | set(c.get("not_screens", []))
        self.bundle = c.get("bundle_id")
        self.device = c.get("simulator", "booted")
        self.settle = float(c.get("settle_seconds", 4))

    def areas(self):
        """Area files to load: the config's `areas` list when set, else every areas/*.json."""
        files = {f.stem: f for f in sorted((self.map / "areas").glob("*.json"))}
        listed = self.cfg.get("areas") or []
        if listed:
            extra = sorted(set(files) - set(listed))
            missing = [a for a in listed if a not in files]
            if (extra or missing) and not getattr(self, "_warned", False):
                self._warned = True
                if extra:
                    print(f"warning: area files not in config `areas`, ignored: {', '.join(extra)}", file=sys.stderr)
                if missing:
                    print(f"warning: config `areas` without a file yet: {', '.join(missing)}", file=sys.stderr)
            files = {a: files[a] for a in listed if a in files}
        out = {}
        for name, f in files.items():
            try:
                out[name] = (f, json.loads(f.read_text()))
            except json.JSONDecodeError as e:
                sys.exit(f"{f.name}: invalid JSON: {e}")
        return out

    def screens(self):
        for _, (_, a) in self.areas().items():
            yield from a.get("screens", [])


def view_types(view):
    """Type names in a screen's `view` field; parenthesized state text is ignored."""
    return TYPE_RE.findall(re.sub(r"\([^)]*\)", "", view or ""))


def primary_type(view):
    t = view_types(view)
    return t[0] if t else view


def distinct_live(screens):
    """Screens that count in every number: not unreachable or removed, not a same_view_as alias."""
    return [s for s in screens if s.get("status") not in ("unreachable", "removed") and not s.get("same_view_as")]


def variant_counts(screens, job):
    """Screens per variant of one pattern job. One basis (distinct live screens) for build, summary
    and baseline, so the same question never gets two numbers."""
    return collections.Counter(str((s.get("patterns") or {}).get(job)) for s in distinct_live(screens))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def show(path):
    """Paths as printed: home folder shortened to ~ so logs and examples carry no user name."""
    p, home = str(path), str(Path.home())
    return "~" + p[len(home):] if p.startswith(home) else p


def now_stamp():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")


def git(ctx, *args):
    r = subprocess.run(["git", *args], capture_output=True, text=True, cwd=ctx.root)
    return r.stdout.strip() if r.returncode == 0 else None


# ---------- code scan ----------

def code_presented_types(ctx):
    """Every screen-like type constructed shortly after a presentation opener. Over-inclusive on
    purpose: an orphan gets triaged, a miss is never seen."""
    found = collections.defaultdict(set)
    if not ctx.src.exists():
        sys.exit(f"source_root not found: {ctx.src}")
    for f in ctx.src.rglob(f"*{ctx.ext}"):
        rel = str(f.relative_to(ctx.src))
        if any(x in rel for x in ctx.exclude):
            continue
        text = f.read_text(errors="ignore")
        for m in ctx.opener.finditer(text):
            chunk = text[m.end(): m.end() + WINDOW]
            nxt = ctx.opener.search(chunk)
            if nxt:
                chunk = chunk[: nxt.start()]
            line = text.count("\n", 0, m.start()) + 1
            for t in ctx.screenish.findall(chunk):
                if t not in ctx.not_screens:
                    found[t].add(f"{rel}:{line}")
    return found


# ---------- commands ----------

def cmd_init(args):
    cfg = Path.cwd() / CONFIG_NAME
    if cfg.exists():
        sys.exit(f"{cfg} exists; edit it instead")
    tpl = Path(__file__).resolve().parent.parent / "templates" / CONFIG_NAME
    write_json(cfg, {**json.loads(tpl.read_text()), "areas": [args.area]})
    ctx = Ctx(cfg)
    area = ctx.map / "areas" / f"{args.area}.json"
    if not area.exists():
        write_json(area, {"area": args.area, "head": git(ctx, "rev-parse", "--short", "HEAD"),
                          "screens": [], "features": [], "flows": [], "pattern_variants": []})
    print(f"wrote {cfg.name} and {area.relative_to(ctx.root)}; set source_root, bundle_id and shots_dir next, "
          f"and add each new area to `areas`")


def cmd_build(ctx, _):
    areas = ctx.areas()
    screens = sorted((s for _, a in areas.values() for s in a.get("screens", [])), key=lambda s: s["id"])
    feats = [f for _, a in areas.values() for f in a.get("features", [])]
    flows = [f for _, a in areas.values() for f in a.get("flows", [])]
    canon_file = ctx.map / "canonical.json"
    canonical = json.loads(canon_file.read_text()) if canon_file.exists() else {}
    pv = collections.defaultdict(lambda: collections.defaultdict(lambda: {"screens": set(), "defined_in": None}))
    for s in distinct_live(screens):
        for job, variant in (s.get("patterns") or {}).items():
            if variant:
                pv[job][str(variant)]["screens"].add(s["id"])
    for _, a in areas.values():
        for v in a.get("pattern_variants", []):
            slot = pv[v.get("job", "?")][str(v.get("variant", "?"))]
            slot["defined_in"] = slot["defined_in"] or v.get("defined_in")
    patterns = {job: [{"variant": k, "count": len(v["screens"]), "screens": sorted(v["screens"]),
                       "defined_in": v["defined_in"], "canonical": canonical.get(job) == k}
                      for k, v in sorted(vs.items(), key=lambda kv: (-len(kv[1]["screens"]), kv[0]))]
                for job, vs in sorted(pv.items())}
    for s in screens:
        drift = [j for j, c in canonical.items() if (s.get("patterns") or {}).get(j) not in (c, "none", None)]
        if canonical:
            s["drift"] = drift
    heads = sorted({a.get("head") for _, a in areas.values() if a.get("head")})
    meta = {"schema": 1, "heads": heads}
    for name, data in [("screens", screens), ("features", feats), ("flows", flows)]:
        write_json(ctx.map / f"{name}.json", {**meta, name: data})
    write_json(ctx.map / "patterns.json", {**meta, "patterns": patterns})
    print(f"built: {len(screens)} screens, {len(feats)} features, {len(flows)} flows, "
          f"{sum(len(v) for v in patterns.values())} pattern variants over {len(patterns)} jobs")


def cmd_check(ctx, args):
    screens = list(ctx.screens())
    problems = []
    ids = collections.Counter(s.get("id") for s in screens)
    problems += [f"duplicate id {i} ({n}x)" for i, n in ids.items() if n > 1]
    for s in screens:
        sid = s.get("id", "?")
        if not ID_RE.match(sid):
            problems.append(f"{sid}: id does not match <area>-NNN-slug")
        miss = [k for k in REQUIRED if not s.get(k)]
        if miss:
            problems.append(f"{sid}: missing {', '.join(miss)}")
        if s.get("status") == "unreachable" and not s.get("unreachable_reason"):
            problems.append(f"{sid}: unreachable without reason")
        if s.get("status") == "captured" and not s.get("captured_head"):
            problems.append(f"{sid}: captured without captured_head")
        gaps = [j for j in ctx.jobs if j not in (s.get("patterns") or {})]
        if gaps:
            problems.append(f"{sid}: no pattern entry for {', '.join(gaps)}")
    by_id = {s.get("id"): s for s in screens}
    by_view, mapped = collections.defaultdict(list), set()
    for s in screens:
        by_view[primary_type(s.get("view"))].append(s["id"])
        mapped.update(view_types(s.get("view")))
        ref = s.get("same_view_as")
        if ref and (ref not in by_id or by_id[ref].get("same_view_as")):
            problems.append(f"{s['id']}: same_view_as {ref} is missing or is itself an alias")
    dupes = {}
    for v, vids in by_view.items():
        if len(vids) < 2:
            continue
        canon = [i for i in vids if not by_id[i].get("same_view_as")]
        if len(canon) != 1 or any(by_id[i].get("same_view_as") not in (None, canon[0]) for i in vids):
            dupes[v] = vids
    aliases = sum(1 for s in screens if s.get("same_view_as"))
    presented = code_presented_types(ctx)
    orphans = {t: sorted(sites) for t, sites in presented.items() if t not in mapped}
    status = collections.Counter(s.get("status") for s in screens)
    print(f"screens {len(screens)} ({len(screens) - aliases} distinct, {aliases} same_view_as) · "
          f"status {dict(sorted(status.items()))} · presented view types in code {len(presented)} · "
          f"mapped {len(mapped & set(presented))} · not mapped {len(orphans)}")
    if dupes:
        print(f"\nview types mapped more than once without one canonical entry ({len(dupes)}):")
        for v, i in sorted(dupes.items()):
            print(f"  {v}: {', '.join(i)}")
    if orphans:
        print(f"\npresented in code but not mapped ({len(orphans)}):")
        for t, sites in sorted(orphans.items()):
            print(f"  {t}  <- {sites[0]}" + (f" (+{len(sites) - 1})" if len(sites) > 1 else ""))
    if problems:
        print(f"\nfield problems ({len(problems)}):")
        for p in problems[: args.limit]:
            print("  " + p)
        if len(problems) > args.limit:
            print(f"  … {len(problems) - args.limit} more")
    if args.strict:
        pending = [s["id"] for s in screens if s.get("status") == "pending"]
        if pending:
            print(f"\nstill pending capture ({len(pending)}): {', '.join(pending[:10])}")
            problems.append("pending")
    ok = not problems and not orphans and not dupes
    print("\nCHECK", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


def numbers(ctx):
    """The before/after numbers every wave is measured against."""
    screens = list(ctx.screens())
    live = [s for s in screens if s.get("status") not in ("unreachable", "removed")]
    distinct = distinct_live(screens)
    variants = {j: len(variant_counts(screens, j)) for j in ctx.jobs}
    taps = sorted(s["taps_from_home"] for s in distinct if isinstance(s.get("taps_from_home"), int))
    blocking = [s["id"] for s in distinct if (s.get("loading_blocks") is True)]
    flows = [f for _, a in ctx.areas().values() for f in a.get("flows", [])]
    return {"screens": len(live), "distinct_screens": len(distinct), "variants_per_job": variants,
            "variants_total": sum(variants.values()), "blocking_loaders": len(blocking),
            "taps_from_home_median": taps[len(taps) // 2] if taps else None,
            "screens_4plus_taps": sum(t >= 4 for t in taps),
            "flow_taps": {f["id"]: f.get("taps") for f in flows if isinstance(f.get("taps"), int)}}


def cmd_summary(ctx, _):
    areas = ctx.areas()
    for name, (_, a) in areas.items():
        sc = a.get("screens", [])
        kinds = collections.Counter(s.get("kind") for s in sc)
        status = collections.Counter(s.get("status") for s in sc)
        decided = collections.Counter(s["verdict"].get("verdict") for s in sc if s.get("verdict"))
        proposed = collections.Counter(s["proposed_verdict"].get("verdict") for s in sc
                                       if s.get("proposed_verdict") and not s.get("verdict"))
        print(f"{name:10} screens {len(sc):3}  kinds {dict(kinds)}  status {dict(status)}  "
              f"verdicts {dict(decided)}  proposed {dict(proposed)}  "
              f"features {len(a.get('features', []))}  flows {len(a.get('flows', []))}")
    screens = list(ctx.screens())
    canon_file = ctx.map / "canonical.json"
    canonical = json.loads(canon_file.read_text()) if canon_file.exists() else {}
    print(f"\nvariants per pattern job over {len(distinct_live(screens))} distinct live screens (top 5 each"
          + (", drift = screens off the canonical" if canonical else "") + "):")
    for job in ctx.jobs:
        c = variant_counts(screens, job)
        custom = sum(n for k, n in c.items() if k.startswith("custom"))
        drift = ""
        if job in canonical:
            drift = f" · drift {sum(n for k, n in c.items() if k not in (canonical[job], 'none'))}"
        print(f"  {job:11} {len(c):3} variants, {custom:3} custom-made{drift} · " +
              ", ".join(f"{k} {n}" for k, n in c.most_common(5)))
    now = numbers(ctx)
    base_file = ctx.map / "baseline.json"
    if base_file.exists():
        base = json.loads(base_file.read_text())["numbers"]
        print(f"\nagainst baseline ({json.loads(base_file.read_text())['frozen']}):")
        for k in ("screens", "distinct_screens", "variants_total", "blocking_loaders",
                  "taps_from_home_median", "screens_4plus_taps"):
            print(f"  {k:22} {base.get(k)!s:>5} -> {now.get(k)!s:>5}")
        for fid, t in now["flow_taps"].items():
            if fid in base.get("flow_taps", {}) and base["flow_taps"][fid] != t:
                print(f"  flow {fid}: {base['flow_taps'][fid]} -> {t} taps")
    else:
        print(f"\nnumbers: {json.dumps({k: v for k, v in now.items() if k != 'flow_taps'})}")


def cmd_baseline(ctx, args):
    f = ctx.map / "baseline.json"
    if f.exists() and not args.force:
        sys.exit("baseline.json exists: the 'before' is frozen once. Pass --force only to re-freeze on purpose.")
    write_json(f, {"frozen": now_stamp(), "head": git(ctx, "rev-parse", "--short", "HEAD"), "numbers": numbers(ctx)})
    print(f"froze {f.relative_to(ctx.root)}")


def cmd_diff(ctx, args):
    changed = []
    src_rel = os.path.relpath(ctx.src, ctx.root)
    for s in ctx.screens():
        head = s.get("captured_head")
        if not head:
            continue
        paths = [str(Path(src_rel) / p) for p in s.get("source", [])]
        out = git(ctx, "diff", "--name-only", head, args.to, "--", *paths)
        if out is None:
            print(f"{s['id']}: git could not diff from {head}", file=sys.stderr)
        elif out:
            changed.append(s["id"])
    print("\n".join(changed) if changed else "no captured screen changed")


def cmd_capture(ctx, args):
    if not ctx.bundle:
        sys.exit("set bundle_id in the config first")
    tag = args.tag or git(ctx, "rev-parse", "--short", "HEAD") or time.strftime("%Y%m%d")
    only = set(args.only or [])
    if args.changed:
        ids = subprocess.run([sys.executable, __file__, "--config", str(ctx.cfg_path), "diff"],
                             capture_output=True, text=True).stdout.split()
        only |= set(ids)
    run = (lambda cmd: print(" ".join(show(c) for c in cmd))) if args.dry_run else (
        lambda cmd: subprocess.run(cmd, capture_output=True))
    todo, done, confirm = [], [], []
    for s in ctx.screens():
        if s.get("status") in ("unreachable", "removed") or s.get("same_view_as"):
            continue
        if only and s["id"] not in only:
            continue
        r = s.get("route")  # null = not discovered yet; {} or empty lists = plain launch on purpose
        expect = s.get("expect_text") or [s["name"]]
        if r is None:
            todo.append({"id": s["id"], "name": s["name"], "route": None, "expect": expect,
                         "note": "no recipe yet: discover one and store it"})
            continue
        if r.get("taps"):
            todo.append({"id": s["id"], "name": s["name"], "route": r, "expect": expect})
            continue
        out = ctx.shots / s["id"] / f"{tag}.png"
        if not args.dry_run:
            out.parent.mkdir(parents=True, exist_ok=True)
        run(["xcrun", "simctl", "launch", "--terminate-running-process", ctx.device, ctx.bundle,
             *r.get("launch_args", [])])
        if r.get("deep_link"):
            run(["xcrun", "simctl", "openurl", ctx.device, r["deep_link"]])
        if not args.dry_run:
            time.sleep(ctx.settle)
        run(["xcrun", "simctl", "io", ctx.device, "screenshot", str(out)])
        if args.dry_run:
            print(f"# expect: {', '.join(expect)}")
        done.append(s["id"])
        confirm.append({"id": s["id"], "name": s["name"], "route": r, "expect": expect, "shot": show(out)})
    todo_file = ctx.shots / f"capture-todo-{tag}.json"
    if not args.dry_run:
        write_json(todo_file, {"tag": tag, "screens": todo, "replayed": confirm})
    verb = "would replay" if args.dry_run else "replayed"
    print(f"\n{verb} {len(done)} screens headlessly; {len(todo)} need taps or a recipe -> {show(todo_file)}")
    print("Shots are saved, not confirmed: a capture agent checks each `replayed` entry against the accessibility "
          "tree (its `expect` text), then runs `mark`.")


def cmd_mark(ctx, args):
    head = args.head or git(ctx, "rev-parse", "--short", "HEAD")
    want, hit = set(args.ids), set()
    for _, (f, a) in ctx.areas().items():
        changed = False
        for s in a.get("screens", []):
            if s["id"] in want:
                s["status"], s["captured_head"] = "captured", head
                hit.add(s["id"])
                changed = True
        if changed:
            write_json(f, a)
    print(f"marked {len(hit)} captured at {head}" + (f"; unknown ids: {sorted(want - hit)}" if want - hit else ""))


REVIEW_CSS = """
:root{--paper:#f5f5f5;--ink:#111;--muted:#5b5b5b;--line:#d4d4d4;--accent:#d2452f}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.45 -apple-system,system-ui,sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px 80px}h1{font-size:28px;margin:0}
.stamp{font:12px ui-monospace,monospace;color:var(--muted);margin:4px 0 20px}
.row{display:grid;grid-template-columns:120px 1fr;gap:16px;border-top:1px solid var(--line);padding:16px 0}
.row img{width:120px;border:1px solid var(--ink);background:#ddd}.id{font:12px ui-monospace,monospace;color:var(--muted)}
.tag{display:inline-block;font:700 11px ui-monospace,monospace;border:1px solid var(--ink);padding:1px 6px;margin-right:6px}
.btns button{font:700 12px ui-monospace,monospace;border:1px solid var(--ink);background:transparent;padding:6px 10px;margin:8px 6px 6px 0;cursor:pointer}
.btns button.on{background:var(--ink);color:var(--paper)}textarea{width:100%;min-height:44px;font:inherit;border:1px solid var(--line);padding:6px}
.bar{position:sticky;top:0;background:var(--paper);border-bottom:1px solid var(--ink);padding:10px 0;display:flex;gap:12px;align-items:center;z-index:2}
.bar button{font:700 13px ui-monospace,monospace;background:var(--accent);color:#fff;border:0;padding:8px 14px;cursor:pointer}
h2{font-size:18px;margin:28px 0 4px}details summary{cursor:pointer;list-style:revert}details summary h2{display:inline}
.general{margin-top:32px}.passall{font:700 12px ui-monospace,monospace;border:1px solid var(--ink);background:transparent;padding:6px 10px;margin:8px 0;cursor:pointer}
@media (max-width:560px){.row{grid-template-columns:1fr}.row img{width:160px}}
"""

REVIEW_JS = """
const KEY='app-map-review-'+document.body.dataset.stamp;
let st={};try{st=JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){}
function save(){try{localStorage.setItem(KEY,JSON.stringify(st))}catch(e){};count()}
function count(){const n=Object.values(st).filter(v=>v.v).length;document.getElementById('n').textContent=n+' / '+document.querySelectorAll('.row').length+' decided'}
document.querySelectorAll('.row').forEach(r=>{const id=r.dataset.id;st[id]=st[id]||{};
 r.querySelectorAll('.btns button').forEach(b=>{if(st[id].v===b.textContent)b.classList.add('on');
  b.onclick=()=>{st[id].v=b.textContent;r.querySelectorAll('.btns button').forEach(x=>x.classList.toggle('on',x===b));save()}});
 const t=r.querySelector('textarea');t.value=st[id].c||'';t.oninput=()=>{st[id].c=t.value;save()}});
const pa=document.getElementById('passall');if(pa)pa.onclick=()=>{document.querySelectorAll('.row.keep').forEach(r=>{
 const id=r.dataset.id;if(st[id].v)return;st[id].v='PASS';r.querySelectorAll('.btns button').forEach(x=>x.classList.toggle('on',x.textContent==='PASS'))});save()};
const g=document.getElementById('general');let gc='';try{gc=localStorage.getItem(KEY+'-general')||''}catch(e){}
g.value=gc;g.oninput=()=>{try{localStorage.setItem(KEY+'-general',g.value)}catch(e){}};
document.getElementById('copy').onclick=()=>{const out=[...document.querySelectorAll('.row')].map(r=>({id:r.dataset.id,
 proposed:r.dataset.proposed,into:r.dataset.into||null,decision:(st[r.dataset.id]||{}).v||null,comment:(st[r.dataset.id]||{}).c||''}));
 navigator.clipboard.writeText(JSON.stringify({review:document.body.dataset.stamp,comment:g.value,rows:out},null,1)).then(()=>{document.getElementById('copy').textContent='COPIED'})};
count();
"""


def cmd_review(ctx, args):
    e = html.escape
    stamp = now_stamp()
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    order = {"cut": 0, "hide": 1, "merge": 2, "keep": 3}
    rows, keeps = [], []
    for s in sorted(ctx.screens(), key=lambda s: (order.get((s.get("proposed_verdict") or {}).get("verdict"), 9), s["id"])):
        pv = s.get("proposed_verdict") or {}
        if s.get("same_view_as") or s.get("verdict") or not pv:
            continue
        shot = ctx.shots / s["id"] / f"{args.tag}.png" if args.tag else None
        img = '<div></div>'
        if shot and shot.exists():  # copied next to the page so it opens anywhere and carries no local path
            (out.parent / "thumbs").mkdir(exist_ok=True)
            shutil.copy(shot, out.parent / "thumbs" / f"{s['id']}.png")
            img = f'<img src="thumbs/{e(s["id"])}.png" alt="">'
        into = pv.get("into") or ""
        keep = pv.get("verdict") == "keep"
        (keeps if keep else rows).append(
            f'<section class="row{" keep" if keep else ""}" data-id="{e(s["id"])}" data-proposed="{e(pv.get("verdict", ""))}" data-into="{e(into)}">{img}<div>'
            f'<div class="id">{e(s["id"])} · {e(s.get("kind", ""))} · {s.get("taps_from_home", "?")} taps from home</div>'
            f'<h3 style="margin:4px 0">{e(s["name"])}</h3><p style="margin:0 0 6px">{e(s.get("job", ""))}</p>'
            f'<p style="margin:0"><span class="tag">PROPOSED {e(pv.get("verdict", "").upper())}</span>'
            f'{"into " + e(into) + " · " if into else ""}{e(pv.get("reason", ""))}</p>'
            f'<div class="btns"><button>PASS</button><button>FAIL</button><button>SKIP</button><button>REVISE</button></div>'
            f'<textarea placeholder="Comment (always read)"></textarea></div></section>')
    body = f'<h2>Cut, hide and merge ({len(rows)})</h2>' + ("".join(rows) or "<p>No open cut, hide or merge proposals.</p>")
    if keeps:
        body += (f'<details><summary><h2>Proposed keeps ({len(keeps)})</h2></summary>'
                 f'<button class="passall" id="passall">PASS ALL UNDECIDED KEEPS</button>{"".join(keeps)}</details>')
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Verdict Review</title><style>{REVIEW_CSS}</style></head><body data-stamp="{e(stamp)}"><main>'
            f'<h1>Screen verdicts</h1><div class="stamp">CREATED {e(stamp)} · {len(rows)} cut / hide / merge rows · '
            f'{len(keeps)} proposed keeps (collapsed below)</div>'
            f'<div class="bar"><button id="copy">COPY DECISIONS</button><span id="n"></span></div>'
            f'{body}<div class="general"><h2>General comment</h2>'
            f'<textarea id="general" placeholder="Anything not tied to one screen (always read)"></textarea></div>'
            f'</main><script>{REVIEW_JS}</script></body></html>')
    out.write_text(page)
    print(f"wrote {show(out)} ({len(rows)} cut / hide / merge rows, {len(keeps)} proposed keeps)")


def cmd_apply_verdicts(ctx, args):
    data = json.loads(Path(args.decisions).read_text())
    date = datetime.date.today().isoformat()
    rows = data.get("rows", [])
    by_row = {r["id"]: r for r in rows if r.get("decision")}
    undecided = [r["id"] for r in rows if not r.get("decision")]
    applied, revise, skipped, unknown = 0, [], [], set(by_row)
    for _, (f, a) in ctx.areas().items():
        changed = False
        for s in a.get("screens", []):
            r = by_row.get(s["id"])
            if not r:
                continue
            unknown.discard(s["id"])
            if r["decision"] == "SKIP":
                skipped.append(s["id"])
            elif r["decision"] == "PASS":
                s["verdict"] = {"verdict": r["proposed"], "into": r.get("into"), "by": args.by, "date": date,
                                "quote": r.get("comment", "")}
                applied += 1
                changed = True
            elif r["decision"] in ("FAIL", "REVISE"):
                s.setdefault("review_log", []).append({"date": date, "decision": r["decision"], "comment": r.get("comment", "")})
                revise.append(s["id"])
                changed = True
        if changed:
            write_json(f, a)
    print(f"applied {applied} verdicts by {args.by}; to revise and ask again: {', '.join(revise) or 'none'}")
    if skipped or undecided:
        print(f"skipped {len(skipped)}, undecided {len(undecided)} (still open, ask again): "
              f"{', '.join(skipped + undecided)}")
    if unknown:
        print(f"unknown ids, not applied: {', '.join(sorted(unknown))}")
    if data.get("comment"):
        print(f"general comment from {args.by}: {data['comment']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help=f"path to {CONFIG_NAME} (default: search upward)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--area", default="home")
    sub.add_parser("build")
    c = sub.add_parser("check")
    c.add_argument("--limit", type=int, default=40)
    c.add_argument("--strict", action="store_true", help="also fail on screens still pending capture")
    sub.add_parser("summary")
    b = sub.add_parser("baseline")
    b.add_argument("--force", action="store_true")
    d = sub.add_parser("diff")
    d.add_argument("--to", default="HEAD")
    cp = sub.add_parser("capture")
    cp.add_argument("--tag")
    cp.add_argument("--only", nargs="*")
    cp.add_argument("--changed", action="store_true", help="only screens `diff` reports")
    cp.add_argument("--dry-run", action="store_true", help="print the simctl commands, run nothing")
    m = sub.add_parser("mark")
    m.add_argument("ids", nargs="+")
    m.add_argument("--head")
    r = sub.add_parser("review")
    r.add_argument("--out", default="app-map-review/verdicts.html")
    r.add_argument("--tag", help="shot tag to show as thumbnails")
    av = sub.add_parser("apply-verdicts")
    av.add_argument("decisions", help="JSON file pasted from the review page's COPY DECISIONS")
    av.add_argument("--by", required=True, help="who decided (the product owner)")
    a = ap.parse_args()
    if a.cmd == "init":
        return cmd_init(a)
    ctx = Ctx(find_config(a.config))
    {"build": cmd_build, "check": cmd_check, "summary": cmd_summary, "baseline": cmd_baseline,
     "diff": cmd_diff, "capture": cmd_capture, "mark": cmd_mark, "review": cmd_review,
     "apply-verdicts": cmd_apply_verdicts}[a.cmd](ctx, a)


if __name__ == "__main__":
    main()
