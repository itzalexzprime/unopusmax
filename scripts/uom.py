#!/usr/bin/env python3
"""UnOpusMAX helper: config, model switching, usage logging, stats.

Stdlib only. Subcommands: status | big <opus|fable> | mode <cheap|balanced|quality>
| apply | log-stop | stats [--json] | reset-stats
"""
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("UNOPUSMAX_HOME") or Path.home() / ".claude" / "unopusmax")
CONFIG = HOME / "config.json"
USAGE = HOME / "usage.jsonl"

SWITCHABLE = ("architect", "debugger")  # tracker is deliberately NOT here
AGENTS = ("scout", "builder", "architect", "debugger", "tracker")
BIG_MODELS = ("opus", "fable")
MODES = ("cheap", "balanced", "quality")
DEFAULT_CONFIG = {"mode": "balanced", "big": "opus", "notice": ""}

# USD per million tokens: input, output, cache_write (5m), cache_read.
# Source: platform.claude.com pricing page, checked 2026-12-19. Estimates only.
PRICES = {
    "haiku": (0.10, 0.50, 0.125, 0.01),
    "sonnet": (2.00, 10.00, 2.50, 0.10),
    "opus": (4.00, 20.00, 5.00, 0.20),
    "fable": (8.00, 40.00, 10.00, 0.20),
}

MODE_TEXT = {
    "cheap": "cheap: use scout and builder for everything. Call architect or debugger only after builder failed the same task twice.",
    "balanced": "balanced: architect plans big or multi-file changes; debugger takes hard bugs. scout and builder do the rest.",
    "quality": "quality: architect plans every change before builder starts; debugger reviews any failure.",
}


def load_config():
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return {**DEFAULT_CONFIG, **{k: v for k, v in data.items() if k in DEFAULT_CONFIG}}


def save_config(cfg):
    HOME.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps({**cfg, "root": str(ROOT)}, indent=2), encoding="utf-8")


def agent_file(name):
    return ROOT / "agents" / f"{name}.md"


def read_model(name):
    m = re.search(r"^model:[ \t]*(\S+)", agent_file(name).read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else None


def write_model(name, model):
    """Rewrite the `model:` line inside the frontmatter of one agent file."""
    if name not in SWITCHABLE:
        raise ValueError(f"{name} is never switchable")
    path = agent_file(name)
    text = path.read_text(encoding="utf-8")
    new = re.sub(r"^(model:[ \t]*)\S+", rf"\g<1>{model}", text, count=1, flags=re.M)
    if new != text:
        path.write_text(new, encoding="utf-8")


def apply_config(cfg):
    for name in SWITCHABLE:
        try:
            write_model(name, cfg["big"])
        except OSError as exc:  # read-only plugin dir: report, do not crash a hook
            cfg["notice"] = f"Could not write {name}.md ({exc.__class__.__name__}). Model switch not applied."


def family(model_id):
    mid = (model_id or "").lower()
    for fam in PRICES:
        if fam in mid:
            return fam
    return None


def cost(fam, tokens):
    pin, pout, pcw, pcr = PRICES[fam]
    return (
        tokens["in"] * pin + tokens["out"] * pout + tokens["cw"] * pcw + tokens["cr"] * pcr
    ) / 1_000_000


def read_transcript(path):
    """Sum usage per model from a subagent JSONL transcript (dedupe by message id)."""
    last = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                msg = rec.get("message") or {}
                if msg.get("role") != "assistant" or not msg.get("usage"):
                    continue
                last[msg.get("id") or f"line{i}"] = (msg.get("model"), msg["usage"])
    except OSError:
        return {}
    per = {}
    for model, u in last.values():
        fam = family(model)
        if not fam:
            continue
        t = per.setdefault(fam, {"in": 0, "out": 0, "cw": 0, "cr": 0, "model": model})
        t["in"] += u.get("input_tokens") or 0
        t["out"] += u.get("output_tokens") or 0
        t["cw"] += u.get("cache_creation_input_tokens") or 0
        t["cr"] += u.get("cache_read_input_tokens") or 0
    return per


def normalize_agent(agent_type):
    name = (agent_type or "").split(":")[-1]
    return name if name in AGENTS else None


def cmd_log_stop():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    name = normalize_agent(event.get("agent_type"))
    if not name:
        return 0
    cfg = load_config()
    per = read_transcript(event.get("agent_transcript_path") or "")
    if not per:
        return 0
    base = cfg["big"]
    # tracker has no baseline: without UnOpusMAX there is no tracker.
    models, with_cost, base_cost = {}, 0.0, 0.0
    for fam, t in per.items():
        c = cost(fam, t)
        models[fam] = {**t, "usd": round(c, 6)}
        with_cost += c
        if name != "tracker":
            base_cost += cost(base, t)
    record = {
        "ts": int(time.time()),
        "session": event.get("session_id"),
        "agent": name,
        "big": base,
        "models": models,
        "with_usd": round(with_cost, 6),
        "baseline_usd": round(base_cost, 6),
    }
    HOME.mkdir(parents=True, exist_ok=True)
    with open(USAGE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    # Fable fallback: asked for fable but the subagent ran on something else.
    if cfg["big"] == "fable" and name in SWITCHABLE and "fable" not in per:
        cfg.update(big="opus", notice="Fable did not run on your plan. Reverted architect and debugger to Opus.")
        apply_config(cfg)
        save_config(cfg)
    return 0


def cmd_apply():
    cfg = load_config()
    apply_config(cfg)
    save_config(cfg)
    ctx = (
        f"UnOpusMAX is active. Mode {MODE_TEXT[cfg['mode']]} "
        f"Big model: {cfg['big']}. Delegate per the unopusmax-routing skill."
    )
    if cfg["notice"]:
        ctx += f" Notice: {cfg['notice']}"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}))
    return 0


def cmd_status():
    cfg = load_config()
    print(f"UnOpusMAX status\n  mode: {cfg['mode']}\n  big model: {cfg['big']}")
    for name in AGENTS:
        print(f"  {name}: {read_model(name)}")
    if cfg["notice"]:
        print(f"  notice: {cfg['notice']}")
    return 0


def cmd_big(value):
    if value not in BIG_MODELS:
        print(f"Unknown model '{value}'. Use: {', '.join(BIG_MODELS)}")
        return 1
    cfg = load_config()
    cfg.update(big=value, notice="")
    apply_config(cfg)
    save_config(cfg)
    print(f"architect and debugger now use {value}. tracker stays haiku.")
    if value == "fable":
        print("If Fable is not on your plan, the first run falls back to Opus and this setting reverts automatically.")
    print("Start a new session if /agents still shows the old model.")
    return 0


def cmd_mode(value):
    if value not in MODES:
        print(f"Unknown mode '{value}'. Use: {', '.join(MODES)}")
        return 1
    cfg = load_config()
    cfg["mode"] = value
    save_config(cfg)
    print(f"mode set to {MODE_TEXT[value]}")
    print("Takes effect next session; say it in chat to apply now.")
    return 0


def load_usage():
    rows = []
    try:
        with open(USAGE, encoding="utf-8") as fh:
            for line in fh:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return rows


def summarize(rows):
    per, with_total, base_total = {}, 0.0, 0.0
    escalations = 0
    for r in rows:
        with_total += r["with_usd"]
        base_total += r["baseline_usd"]
        escalations += r["agent"] == "debugger"
        slot = per.setdefault(r["agent"], {"runs": 0, "in": 0, "out": 0, "usd": 0.0})
        slot["runs"] += 1
        for t in r["models"].values():
            slot["in"] += t["in"] + t["cw"] + t["cr"]
            slot["out"] += t["out"]
        slot["usd"] += r["with_usd"]
    saved = base_total - with_total
    pct = (saved / base_total * 100) if base_total > 0 else 0.0
    return {
        "with_usd": round(with_total, 4),
        "baseline_usd": round(base_total, 4),
        "saved_usd": round(saved, 4),
        "saved_pct": round(pct, 1),
        "escalations": escalations,
        "per_agent": per,
    }


def cmd_stats(as_json):
    s = summarize(load_usage())
    if as_json:
        print(json.dumps(s, indent=2))
        return 0
    cfg = load_config()
    print("UnOpusMAX usage (subagent work only)")
    print(f"  with UnOpusMAX : ${s['with_usd']:.4f}")
    print(f"  baseline (est.): ${s['baseline_usd']:.4f}  <- same tokens priced at {cfg['big']}")
    print(f"  saved          : ${s['saved_usd']:.4f} ({s['saved_pct']}%)")
    print(f"  escalations    : {s['escalations']} debugger runs")
    print("  per agent:")
    for name, a in s["per_agent"].items():
        print(f"    {name:9} runs={a['runs']:<4} in={a['in']:<9} out={a['out']:<8} ${a['usd']:.4f}")
    print("  The baseline is an estimate, not a second run. Main-session tokens are not counted.")
    return 0


def main(argv):
    sub = argv[1] if len(argv) > 1 else "status"
    arg = argv[2].lower() if len(argv) > 2 else ""
    if sub == "status":
        return cmd_status()
    if sub in BIG_MODELS:  # /unopusmax opus | /unopusmax fable
        return cmd_big(sub)
    if sub == "big":
        return cmd_big(arg)
    if sub == "mode":
        return cmd_mode(arg)
    if sub == "apply":
        return cmd_apply()
    if sub == "log-stop":
        return cmd_log_stop()
    if sub == "stats":
        return cmd_stats(arg == "--json")
    if sub == "reset-stats":
        USAGE.unlink(missing_ok=True)
        print("usage log cleared")
        return 0
    print("Usage: status | opus | fable | mode cheap|balanced|quality | stats")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
