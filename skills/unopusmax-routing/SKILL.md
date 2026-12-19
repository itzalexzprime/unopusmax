---
name: unopusmax-routing
description: How to route work to cheaper subagents. Use at the start of any coding, debugging, or exploration task. Delegates reading to scout, edits to builder, plans to architect, hard bugs to debugger.
---

# UnOpusMAX routing

Your own model is expensive. Hand easy work to cheaper subagents and keep your own context small. A hook cannot switch your model, so delegation is the only lever. Follow these rules.

## Delegate

| Work | Subagent | Model |
|---|---|---|
| Find, grep, read, summarize files. Never read a big file yourself. | `scout` | Haiku |
| Write or edit code, run tests and builds | `builder` | Sonnet |
| Plan a big or multi-file change, architecture and design choices | `architect` | big model |
| Hard or sneaky bugs after two failed attempts | `debugger` | big model |

Give each subagent a self-contained brief: the goal, the file paths, and the test command. Ask scout for a summary, never a dump.

## Mode

The session start message names the active mode. Follow it:

- `cheap`: use only scout and builder. Call architect or debugger only after the escalation rule fires.
- `balanced` (default): architect plans big or multi-file changes. debugger takes hard bugs.
- `quality`: architect plans every change before builder starts.

## Escalation rule

1. If `builder` fails the same task or test twice, stop sending it back.
2. Start `debugger` with the exact error and a list of what was already tried.
3. Pass the debugger's fix to `builder` to apply.

## Limits

- Do not do scout or builder work yourself when a subagent can do it.
- Do not call architect for a one-file, obvious change.
- Skip delegation only when the task is a few lines and the context is already in front of you.
- If architect or debugger fails with a model error, run `/unopusmax opus`.
