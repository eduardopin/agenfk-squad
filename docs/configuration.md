# Configuration

Every threshold is an environment variable read by the hooks at the moment
they run. Set them where Claude Code will inherit them: your shell profile, or
the `env` block of `~/.claude/settings.json`:

```json
{
  "env": {
    "SQUAD_MAX_ORCH": "2",
    "SQUAD_WINDOW": "200000"
  }
}
```

Values are integers. A value that does not parse falls back to the default,
so a typo does not switch the watcher off. The percentages (`SQUAD_CTX_PCT`,
`SQUAD_REREAD`, `SQUAD_REREAD_FLOOR`, `SQUAD_BURN_FULL`), `SQUAD_CTX_BASE` and
`CLAUDE_SESSION_BUDGET` are also clamped to a sane range. The other ceilings
are taken as given: `SQUAD_MAX_REVIEWS=0` denies every reviewer.

**Start here if your setup differs from the defaults:**

- Your model has a **200k window**, not 1M → set `SQUAD_WINDOW=200000` and
  lower `SQUAD_CTX_CEILING` to match (for example `150000`).
- You do **not use herdr** → nothing to set; the automatic switch simply does
  not run, and the session tells you the two commands to type.
- You want the **measurements without the enforcement** → there is no
  observe-only mode yet. Run `session_context.py --watch 60` in a terminal and
  leave the hooks unregistered.

## Switches

| Variable | Default | Effect |
|---|---|---|
| `SQUAD_WATCH` | on | `0` disables the watcher entirely (all seven events) |
| `SQUAD_SWITCH` | on | `0` disables only the automatic session switch; handoffs are still ordered |
| `SQUAD_TURN` | on | `0` disables only the merge queue |
| `SQUAD_ALLOW` | on | `0` disables only the file-prompt answers (`hooks/squad-allow.py`) |

## File prompts nobody answers

A session that writes its handoff stops on Claude Code's "Do you want to create
<file>?" dialog, and the answer is always yes. `hooks/squad-allow.py` runs on the
`PermissionRequest` event for Write, Edit, MultiEdit and NotebookEdit. It is
default-deny: it answers yes in exactly three cases and prints nothing otherwise,
so the dialog appears.

The project root is the session's working directory, resolved. It is not widened to
the git toplevel, and a session started in `/`, in `$HOME` or in a parent of `$HOME`
has no project.

- **A. A new plain file in the project.** Write only, the file does not exist (a
  dangling symlink counts as existing), and the extension is one of `.md .csv .tsv
  .log .png .jpg .jpeg .pdf`. No `.txt`: pytest runs `test*.txt` as doctests, and
  pip, CMake, Conan, apt and buildpacks read `requirements.txt`, `CMakeCache.txt`,
  `conanfile.txt`, `packages.txt`, `apt.txt` and `runtime.txt` as specs. No path
  component under the root starts with a dot or is named `node_modules`, `vendor`,
  `.terraform`, `bin`, `sbin`, `hooks`, `githooks` or `.githooks`, and the name is not
  `CLAUDE*.md`, `AGENT*.md`, `GEMINI*.md`, `COPILOT*.md`, `JULES*.md`, `QWEN*.md`,
  `CRUSH*.md`, `WARP*.md`, `SKILL.md`, `CONVENTIONS.md` or `README*.md` (agents load
  the first ones as instructions, doctest and rustdoc run READMEs). No component of the
  whole absolute path, root included,
  may start with a dot, and the path may not sit under a claude dir or `~/.config`;
  B has the same checks. A session rooted in a dot folder such as `~/.claude` gets nothing.
- **B. Architect plan files.** Write of a new, or Edit and MultiEdit of an existing,
  `.md` or `.json` file under `<project>/docs/architect/`.
- **C. A new handoff.** Write of a new `.md` file under `<project>/.claude/handoffs/`
  or under `<claude dir>/squad/handoffs/` (the claude dir is `~/.claude` and
  `$CLAUDE_CONFIG_DIR`). An existing handoff is never edited without a person, because
  the pickup reads it as instructions, and no other folder of `squad/` is answered.

Whatever the case, it stays silent for paths that steer the agent or hold secrets:
`settings*.json`, anything under `hooks/`, `CLAUDE.md`, `AGENTS.md`,
`.claude/agents|skills|commands|plugins`, `~/.claude/*.json` (and the same under
`CLAUDE_CONFIG_DIR`), `.git/`, `.env*`, `*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`,
`credentials*`, `.aws/`, `.ssh/`, `.mcp.json`, and the squad's own clone. The list is
checked on the path as written and on the path after symlinks and `..` are
resolved, case-insensitively; a match on either refuses, and the allow rules need
both spellings inside the root. The hook never answers deny, and on any doubt or
error it prints nothing. Each allow is one line (time, session, tool, path) in
`~/.claude/squad/allow.log`.

Known race: the hook checks that the file does not exist before the write happens, so a
symlink planted in between could redirect it. Planting one takes a Bash call, and
Bash prompts.

## Skill trials

| Variable | Default | Meaning |
|---|---|---|
| `SKILL_TRIAL_OUT` | `~/.cache/skill-trial` | Folder under which `skills/skill-trial/scripts/trial.sh` writes one folder per run. `--out` overrides it. It is bound writable inside the trial's jail, so `trial.sh` refuses (exit 64, nothing created) a folder that is, holds or sits inside `~/.claude`, `~/.config`, `~/.local`, `~/.ssh` or `~/.aws`, or that is `$HOME` or holds it |

## Main session: when to hand off

See [watcher.md](watcher.md#the-handoff-arithmetic) for the arithmetic.

| Variable | Default | Meaning |
|---|---|---|
| `SQUAD_WINDOW` | 1,000,000 | Context window of the main session, in tokens. When unset, the watcher uses 1M, or a larger value if a status line recorded one in `~/.claude/cache/session-tokens/<session>.json` |
| `SQUAD_CTX_PCT` | 90 | Percent of the window at which the handoff is ordered regardless of anything else. Clamped to 10–100 |
| `SQUAD_REREAD` | 60 | Reread share, in percent, at which the reread rule can fire. Clamped to 10–95 |
| `SQUAD_REREAD_FLOOR` | 50 | Percent of the window that is the lowest the floor can go |
| `SQUAD_BURN_FULL` | 50 | Percent of the session budget at which the floor reaches its lowest point |
| `CLAUDE_SESSION_BUDGET` | 20,000,000 | Weighted tokens one session is expected to spend. `burn_pct` is measured against it |
| `SQUAD_CTX_BASE` | 40,000 | Context of a fresh session that has just read a handoff. Used for the payback and for the minimum floor (2 × this) |
| `SQUAD_CTX_WARN` | 0 (off) | Absolute context, in tokens, for an informational notice |
| `SQUAD_CTX_HANDOFF` | 0 (off) | Absolute context, in tokens, that orders a handoff. Off by default; the percentage rules apply |
| `SQUAD_MAIN_FLOOR` | 150,000 | Context, in tokens, below which the burn and age rules never fire. Above it, a fresh session would not cost more than carrying on |
| `SQUAD_MAIN_BURN` | 15,000,000 | Weighted burn at which a main session above the floor is ordered to hand off, whatever its context |
| `SQUAD_MAIN_AGE` | 28,800 (8 h) | Seconds of work at which a main session above the floor is ordered to hand off. A gap of more than 30 minutes between two measurements is not counted as work |

## Sub-sessions

| Variable | Default | Meaning |
|---|---|---|
| `SQUAD_SUB_CTX_WARN` | 120,000 | Context at which a sub-session is told to wrap up and return its handoff |
| `SQUAD_SUB_CTX_CUT` | 180,000 | Context above which every call is denied except `git` and `agenfk` |
| `SQUAD_SUB_BURN` | 2,000,000 | Weighted burn at which a sub-session is told to return its handoff |

The loop thresholds are constants in `squad-watch.py`, not variables: a
warning at the 3rd identical call in the last 30, a denial at the 5th, and a
denial after 3 identical calls in a row.

## The dispatch brake

| Variable | Default | Meaning |
|---|---|---|
| `SQUAD_CTX_CEILING` | 800,000 | Orchestrator context above which a new dispatch is denied and a handoff ordered |
| `SQUAD_MAX_SUBS` | 60 | Sub-sessions one main session may spawn |
| `SQUAD_MAX_ORCH` | 6 | Sessions that may orchestrate sub-agents at the same time, across the machine |
| `SQUAD_ORCH_HERE` | 500,000 | With no orchestrator slot: below this context the card is implemented in the session itself; at or above it, handoff with the plan |
| `SQUAD_MAX_REVIEWS` | 6 | Reviewer dispatches allowed for the same card. The next one is denied |
| `SQUAD_MEM_CEILING` | 0 (off) | Percent of host memory in use (MemTotal minus MemAvailable) at or above which a new dispatch is denied. The denial names the reading and the ceiling |
| `SQUAD_MEMINFO` | `/proc/meminfo` | File the memory reading comes from. A missing or malformed file never denies |

## The review gate

See [watcher.md](watcher.md#the-review-gate-no-self-approval).

| Variable | Default | Meaning |
|---|---|---|
| `SQUAD_REVIEW_STEPS` | `REVIEW,ADVERSARIAL` | Comma-separated flow steps (case does not matter) that `agenfk verify` may not leave without a recorded reviewer dispatch for the card. The second name is a step of flow 1.0.0, kept in the default for a project still on that version; the four-step flow (2.0.0) has only `REVIEW`. `HEAVY_REVIEW` (also flow 1.0.0) is not in the default: its review is `squad-review`, run by the main session with another model, not a dispatch; name it here to gate it anyway. Empty turns the gate off |
| `SQUAD_REVIEW_MEMORY_DAYS` | 14 | Days a reviewer dispatch for a card is remembered, across sessions, in `~/.claude/squad/reviews/`. Minimum 1 |
| `SQUAD_SELF_REVIEW_OK` | unset | A card id: the owner lets that card through the gate once, and the pass is logged. Set it in the environment Claude Code runs in; a prefix on a command does not reach the hook |

## The merge queue

| Variable | Default | Meaning |
|---|---|---|
| `SQUAD_TURN_HOLD` | 120 | Seconds a merge call may hold the turn; a turn held longer expires (the call never came back) |
| `SQUAD_TURN` | unset | `0` turns off the turn, the conflict check and the seal |
| `SQUAD_SEAL` | unset | `1` turns the merge seal on, `0` off; unset, `git config squad.seal` decides |
| `SQUAD_GH` | `gh` | The GitHub CLI binary used to read a PR's state |

Per repository, with `git config`:

| Setting | Default | Meaning |
|---|---|---|
| `squad.seal` | `false` | `true`: a PR merge or a push to the trunk passes only if the SHA has a SHIP seal (`squad-seal record`) |
| `squad.trunk` | unset | Comma-separated branches that also count as the trunk, besides main, master and the remote's default branch |

`SQUAD_TURN_IDLE`, `SQUAD_TURN_MAX` and `SQUAD_TURN_CLAIM` were removed: the turn now covers only the merge call itself.

## Project decisions

Read by `hooks/squad-decisions.py` (the SessionStart index and the
`squad-decisions` command). See [decisions.md](decisions.md).

| Variable | Default | Meaning |
|---|---|---|
| `SQUAD_DECISIONS` | on | `0` turns the SessionStart index off; the `squad-decisions` command still works |
| `SQUAD_DECISIONS_DIR` | `~/.claude/squad/decisions` | Root of the decision stores; each repository gets `<root>/<repo key>/`, the same key from every worktree |
| `SQUAD_DECISIONS_BUDGET` | 4000 | Bytes the SessionStart index may print; newest first, the rest named as left out |

## The session switch

| Variable | Default | Meaning |
|---|---|---|
| `HERDR_PANE_ID` | set by herdr | The pane the session runs in. Without it there is no automatic switch |
| `HERDR_BIN_PATH` | `herdr` | The herdr binary |
| `SQUAD_SWITCH_PROMPT` | `/clear-pickup pickup` | The command sent to the fresh session. Exists for testing |
| `SQUAD_SWITCH_WAIT` | 600 | Seconds the switch waits for a background shell or monitor before going out anyway |
| `SQUAD_SWITCH_WAIT_AGENT` | 2,400 | Seconds the switch waits for a background sub-agent before going out anyway |
| `SQUAD_SWITCH_BUSY` | 1,800 | Seconds past that deadline the wait keeps going while the session is busy or herdr does not answer; then it gives up |

## The code graph

`hooks/squad-graph.py` reads:

| Variable | Default | Meaning |
|---|---|---|
| `SQUAD_GRAPHIFY` | on | `0` turns the hook off: nothing is spawned, nothing is printed. At install time, `0` also skips installing the graphify CLI |
| `CLAUDE_PROJECT_DIR` | set by Claude Code | Where the hook looks for the graph. Without it, the current directory |
| `GRAPHIFY_OUT` | `graphify-out` | graphify's output directory, relative to the project, as graphify itself reads it |

graphify runs from the hook without the variables it uses to choose a model
(API keys, `AWS_*`, `OLLAMA_*`, `AZURE_OPENAI_*`) and with
`GRAPHIFY_HOOK_STRICT=0`, and the hook prints only graphify's
`additionalContext`, in an answer it builds itself, so no decision, rewritten
input or stop gets through. `hook-guard` in 0.9.91 makes no model call. `HOME`
and `PATH` are passed on, so a later release that did call out could still use a
`claude` CLI on `PATH` or credentials under `$HOME`; a pin bump is where to check.
graphify 0.9.91 does not read `GRAPHIFY_BACKEND`; the hook sets it to `none`
anyway, for a later release that might. Fixed in the script: graphify gets 2 seconds, and the slow notice fires
once when the p95 of its calls passes 500 ms over 20 or more calls. Per-session
counters are in `~/.claude/squad/graph/<session>.json`, updated under a lock,
and files there idle for more than 7 days are removed when a new session starts;
`python3 ~/.claude/hooks/squad-graph.py --report <session>` prints them.

The pin in `hooks/graphify.pin` fixes graphify itself, not its dependencies,
which uv resolves at install time. The hook runs whichever `graphify` comes first
on `PATH`.

## The session report

`skills/session-context/scripts/session_context.py` reads the same variables
as the watcher, so its report and the watcher's decisions agree. It also reads:

| Variable | Default | Meaning |
|---|---|---|
| `CLAUDE_CONTEXT_WINDOW` | unset | Overrides the window assumed for Claude Code sessions in the report |

Default windows assumed per client when nothing else is known: Claude Code
1,000,000; Codex 258,400; pi 128,000.

```bash
session_context.py                       # sessions active in the last 6 hours, all clients
session_context.py --all --hours 48      # everything from the last 48 hours
session_context.py --cwd /path/to/repo   # only sessions of that project
session_context.py --session <id|file> --detail   # one session, with its most re-read files
session_context.py --tasks               # sub-session metrics from metrics.jsonl
session_context.py --watch 60            # refresh every 60 seconds
session_context.py --json                # machine-readable
```

Each session gets a verdict: `CONTINUE`, `COMPACT`, `HANDOFF`, `LOOP` or `IDLE`.

## Choosing your own numbers

The defaults were tuned on one machine with a 1M window. Before changing them,
look at your own data:

```bash
python3 skills/session-context/scripts/session_context.py --all --hours 168
python3 skills/session-context/scripts/session_context.py --tasks
```

Things worth checking:

- **Where do your sessions actually end?** If most stop at 300k on their own,
  the handoff rule never fires and the defaults are irrelevant to you.
- **What share of your spend is sub-sessions?** If it is small, the dispatch
  brake is not your problem.
- **How many reviewer dispatches does a card get?** If the answer is often
  more than three, lower `SQUAD_MAX_REVIEWS` and look at why reviews do not
  converge.

If your numbers suggest different defaults, open an issue with them. That is
the most useful report this project can receive.
