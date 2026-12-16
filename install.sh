#!/usr/bin/env bash
# Links the squad into the user level of Claude Code. Idempotent.
# Never overwrites a real file: it only creates or updates symlinks.
# Never replaces a symlink that resolves into another checkout or repository
# (another installer owns it) unless --force is given.
set -euo pipefail

FORCE=0
for arg in "$@"; do
  case "$arg" in
    --force) FORCE=1 ;;
    -h|--help)
      echo "usage: install.sh [--force]"
      echo "  --force  also replace symlinks that point into another checkout or repository"
      exit 0 ;;
    *) echo "install.sh: unknown option '$arg' (see --help)" >&2; exit 2 ;;
  esac
done

SQUAD="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
ROOT="$(cd "$SQUAD" && pwd -P)"
FOREIGN=()          # "<link> -> <target> (owner <repo>)" for every link left alone

resolve() {         # the fully resolved path, or nothing when it does not resolve
  if command -v realpath >/dev/null 2>&1; then
    realpath "$1" 2>/dev/null || true
  else
    python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1" 2>/dev/null || true
  fi
}

owner_of() {        # the git checkout that holds a path, else its directory
  local p="$1" dir top
  if [ -d "$p" ]; then dir="$p"; else dir="$(dirname "$p")"; fi
  top="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)" || top=""
  echo "${top:-$dir}"
}

link() {
  local src="$1" dst="$2" root="$ROOT" real cur
  # Only what lives in this repository gets linked. A source that is itself a
  # symlink resolving elsewhere (a skill directory pointing at a download, say)
  # would put code nobody reviewed into every session.
  real="$(resolve "$src")"
  case "$real" in
    "$root"/*) ;;
    *)
      echo "REFUSED $src resolves to ${real:-(unresolvable)}, outside the squad repository ($root)." >&2
      echo "        A third-party skill goes in as a copy under skills/vendor/<name>/, with a line in" >&2
      echo "        skills/vendor/LOCK (origin, commit, sha256 from python3 tests/test_vendor.py --hash" >&2
      echo "        skills/vendor/<name>). See \"Proposing a skill\" in CONTRIBUTING.md. The rest is still linked." >&2
      return 1
      ;;
  esac
  if [ -e "$dst" ] && [ ! -L "$dst" ]; then
    echo "SKIPPED $dst exists and is not a symlink — resolve it by hand" >&2
    return 1
  fi
  # A live link into another checkout belongs to whoever installed it (another
  # clone of this squad, a personal skills repository). Replacing it silently
  # would swap the agent or skill every session runs without anyone noticing.
  # A broken link owns nothing and is replaced.
  if [ -L "$dst" ] && [ -e "$dst" ]; then
    cur="$(resolve "$dst")"
    case "$cur" in
      "$root"|"$root"/*) ;;
      *)
        if [ "$FORCE" = 1 ]; then
          echo "FORCED  $dst pointed to $cur (owner $(owner_of "$cur"))" >&2
        else
          FOREIGN+=("$dst -> $cur (owner $(owner_of "$cur"))")
          echo "SKIPPED $dst points into another checkout: $cur" >&2
          return 1
        fi
        ;;
    esac
  fi
  ln -sfn "$src" "$dst"
  echo "ok      $dst -> $src"
}

# The squad is built on AgenFK: every card, gate and verdict goes through its CLI.
# A missing CLI is a warning, not a failure: the links below are still useful.
if ! command -v agenfk >/dev/null 2>&1; then
  echo "WARNING the 'agenfk' CLI is not on PATH. The squad is built on AgenFK:" >&2
  echo "        install it from https://github.com/cglab-public/agenfk before using the agents." >&2
  echo >&2
fi

mkdir -p "$CLAUDE/agents" "$CLAUDE/hooks" "$CLAUDE/skills"
rc=0
for f in "$SQUAD"/agents/*.md; do
  link "$f" "$CLAUDE/agents/$(basename "$f")" || rc=1
done
# the squad's own skills (one directory per skill) and the third-party ones in vendor/
for d in "$SQUAD"/skills/*/ "$SQUAD"/skills/vendor/*/; do
  name="$(basename "$d")"
  [ "$name" = "vendor" ] && continue
  [ -f "$d/SKILL.md" ] || continue
  link "${d%/}" "$CLAUDE/skills/$name" || rc=1
done
link "$SQUAD/CLAUDE.md" "$CLAUDE/CLAUDE.md" || rc=1
link "$SQUAD/hooks/squad-router.py" "$CLAUDE/hooks/squad-router.py" || rc=1
link "$SQUAD/hooks/squad-watch.py" "$CLAUDE/hooks/squad-watch.py" || rc=1
link "$SQUAD/hooks/squad-switch.py" "$CLAUDE/hooks/squad-switch.py" || rc=1
link "$SQUAD/hooks/squad-turn.py" "$CLAUDE/hooks/squad-turn.py" || rc=1
mkdir -p "$HOME/.local/bin"       # the merge queue is called by name: `squad-turn request`
link "$SQUAD/hooks/squad-turn.py" "$HOME/.local/bin/squad-turn" || rc=1

if [ "${#FOREIGN[@]}" -gt 0 ]; then
  echo >&2
  echo "Left alone: ${#FOREIGN[@]} link(s) owned by another checkout or repository:" >&2
  for entry in "${FOREIGN[@]}"; do
    echo "  $entry" >&2
  done
  echo "Two installers are writing the same links. Keep one source per link; to make this" >&2
  echo "repository ($ROOT) the source, run: bash \"$SQUAD/install.sh\" --force" >&2
fi

echo
echo "New agents and skills only show up in sessions started after this step."
echo "Hooks in settings.json (see docs/installation.md): squad-router.py on UserPromptSubmit;"
echo "squad-watch.py on PreToolUse, PostToolUse, SubagentStop, Stop and UserPromptSubmit."
exit $rc
