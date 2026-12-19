---
name: unopusmax
description: Show or change UnOpusMAX settings and usage. Arguments - nothing (status), opus, fable, stats, mode cheap|balanced|quality.
argument-hint: "[opus | fable | stats | mode cheap|balanced|quality]"
disable-model-invocation: true
allowed-tools: Bash
---

Handle the `/unopusmax` command. The user's arguments: `$ARGUMENTS`

Map the first word of the arguments to one action. Allow only these exact forms. Never put other text into a shell command.

| Arguments | Action |
|---|---|
| (empty) | Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" status` |
| `opus` | Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" opus` |
| `fable` | Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" fable` |
| `mode cheap`, `mode balanced`, `mode quality` | Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" mode <that word>` |
| `stats` | Start the `tracker` subagent (Haiku) and ask it to run its stats command. Do not run stats yourself. |
| anything else | Reply with the usage line: `/unopusmax [opus \| fable \| stats \| mode cheap\|balanced\|quality]` |

If `${CLAUDE_PLUGIN_ROOT}` is empty in the command, read the `root` field in `~/.claude/unopusmax/config.json` and use that path instead.

After the script runs, print its output unchanged. For `fable`, if the output says Fable may not be on the plan, repeat that line. If any architect or debugger call later fails with a model error, run the `opus` action and tell the user.
