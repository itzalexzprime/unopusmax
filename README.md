# UnOpusMAX

<p align="center"><img src="assets/banner.svg" alt="UnOpusMAX banner" width="100%"></p>

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg?style=for-the-badge)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-d97757.svg?style=for-the-badge)](https://code.claude.com/docs/en/plugins)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776ab.svg?style=for-the-badge)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-13_passing-2ea043.svg?style=for-the-badge)](tests/test_uom.py)

Save tokens and usage limits. UnOpusMAX sends easy work to the cheapest model that can do it well, so Opus is not wasted on reading files and writing boilerplate.

> [!IMPORTANT]
> **Disclaimer.** This is an independent, unofficial community plugin. It is not affiliated with or endorsed by Anthropic. Savings numbers are **estimates**, not billing data. Read [Limits](#limits) before you trust a percentage.

## Content

- [Features](#features)
- [Install](#install)
- [Commands](#commands)
- [How it works](#how-it-works)
- [Test your savings](#test-your-savings)
- [Limits](#limits)
- [Development](#development)
- [License](#license)

## Features

- **Five subagents, each on the right model.**

  | Agent | Model | Job |
  |---|---|---|
  | `scout` | Haiku | Reads, greps, explores. Returns short summaries, never file dumps. |
  | `builder` | Sonnet | Writes and edits code, runs tests. |
  | `architect` | Opus (switchable) | Plans and design decisions. |
  | `debugger` | Opus (switchable) | Hard bugs, after two failed attempts. |
  | `tracker` | Haiku, always | Shows usage stats. Cannot be switched. |

- **A routing skill** that tells the main agent to delegate, and when to escalate.
- **One command**, `/unopusmax`, for status, model switching, modes, and stats.
- **Usage tracking at zero token cost.** A hook reads the real token counts from each subagent's transcript and logs them to a local file.
- **Fable support.** Switch `architect` and `debugger` to Fable, with an automatic fall back to Opus if your plan lacks it.

## Install

```text
/plugin marketplace add itzalexzprime/unopusmax
/plugin install unopusmax@unopusmax
```

Or try it from a local clone without installing:

```bash
git clone https://github.com/itzalexzprime/unopusmax
claude --plugin-dir ./unopusmax
```

Requires Python 3.8 or newer on your `PATH`. Run `/agents` to confirm the five agents loaded.

## Commands

| Command | What it does |
|---|---|
| `/unopusmax` | Show current mode, big model, and the model of every agent. |
| `/unopusmax opus` | `architect` and `debugger` use Opus (default). |
| `/unopusmax fable` | `architect` and `debugger` use Fable. Falls back to Opus if Fable is not on your plan. |
| `/unopusmax mode cheap` | Big model only after repeated failures. |
| `/unopusmax mode balanced` | Big model plans and takes hard bugs. **Default.** |
| `/unopusmax mode quality` | `architect` plans every change. |
| `/unopusmax stats` | Usage report: with vs without, saved money and percent, per-agent breakdown, escalation count. |

If your install prefixes plugin skills, use `/unopusmax:unopusmax` instead.

## How it works

**Delegation, not switching.** A hook cannot change the model of your main session. So the `unopusmax-routing` skill and a `SessionStart` message tell the main agent to hand work to subagents. Each subagent has its own `model:` line.

**Model switching rewrites two lines.** `/unopusmax fable` rewrites the `model:` line in `agents/architect.md` and `agents/debugger.md`, saves your choice in `~/.claude/unopusmax/config.json`, and a `SessionStart` hook re-applies it after plugin updates. I chose this over the per-call `model` override because it is deterministic and does not depend on the main agent remembering to pass a parameter. `tracker.md` is never touched, and a test enforces that.

**Escalation.** If `builder` fails the same task or test twice, the main agent hands `debugger` the error plus what was tried, then hands the fix back to `builder`.

**Tracking.** A `SubagentStop` hook reads `agent_transcript_path`, sums tokens per model, prices them, and appends one line to `~/.claude/unopusmax/usage.jsonl`. It also prices the same tokens at your big model for the baseline. No model runs for this, so logging costs nothing. `tracker` only runs `stats` and relays the output.

## Test your savings

1. Install, then run a normal task: a multi-file feature, or a bug hunt.
2. Run `/unopusmax stats`.
3. Read **with UnOpusMAX**, **baseline (est.)**, and **saved**.
4. For a real comparison, run the same task twice, once with the plugin disabled, and compare your own usage meter. That is the only true measurement.

## Limits

- **The baseline is an estimate.** It reprices the same subagent tokens at the big model's rates. It is not a second run. A cheaper model may need more or fewer tokens than Opus would have, so the true saving can differ.
- **Main-session tokens are not counted.** Subagent transcripts do not contain them. Your main agent still spends Opus tokens to coordinate.
- **The main model is not switched.** Routing works only through delegation, and the main agent decides whether to follow the skill.
- **Fable detection is best effort.** If Fable is missing from your plan, the switch reverts to Opus after the first architect or debugger run shows it did not run on Fable. If a call errors before any transcript exists, run `/unopusmax opus`.
- **Switches may need a new session** if `/agents` still shows the old model.
- **Prices** live in `scripts/uom.py` (`PRICES`), taken from the public pricing page on 2026-12-19. Update them if rates change.

## Development

```bash
python -m unittest discover -s tests -v
claude plugin validate .
```

Layout: `agents/` (five subagents), `skills/` (routing and command), `hooks/hooks.json`, `scripts/uom.py` (stdlib only).

## License

[MIT](LICENSE)
