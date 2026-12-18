#!/usr/bin/env bash
# Installs your Claude Code coding tools for every repo (user level), straight from GitHub.
# Run once per computer: bash tools/install-claude-toolkit.sh   Re-run any time to update.
# Needs claude, git and python3; graphify also needs uv or pipx. Also used as the cloud setup script.
# Content packs (marketing, LinkedIn, business, design, writing, research) live on your Claude account instead.
set -u
fails=0
run() { "$@" >/dev/null 2>&1 || { echo "FAILED: $*"; fails=$((fails+1)); }; }

# 1. Whole plugins from their GitHub marketplaces. Each line: owner/repo marketplace-name plugin...
while read -r repo market plugins; do
  claude plugin marketplace add "$repo" >/dev/null 2>&1 || true
  claude plugin marketplace update "$market" >/dev/null 2>&1 || true
  for p in $plugins; do
    run claude plugin install "$p@$market" --scope user
    claude plugin update "$p@$market" --scope user >/dev/null 2>&1 || true
  done
done <<'LIST'
alirezarezvani/claude-skills claude-code-skills pw self-improving-agent karpathy-coder i18n-localization
DietrichGebert/ponytail ponytail ponytail
open-gsd/gsd-core gsd-core gsd-core
vercel-labs/agent-browser agent-browser agent-browser
LIST

# 2. Single skills, commands and agents copied from GitHub into ~/.claude (only the folders listed are downloaded)
copy_from() {  # copy_from owner/repo path... ; skills/x -> ~/.claude/skills/x, commands/x.md and agents/x.md likewise
  local repo=$1; shift
  local tmp; tmp=$(mktemp -d)
  if ! git clone -q --depth 1 --filter=blob:none --sparse "https://github.com/$repo" "$tmp" \
     || ! git -C "$tmp" sparse-checkout set --no-cone "$@" >/dev/null 2>&1; then
    echo "FAILED: download from $repo"; fails=$((fails+1)); rm -rf "$tmp"; return
  fi
  for p in "$@"; do
    case "$p" in */commands/*|commands/*) kind=commands ;; */agents/*|agents/*) kind=agents ;; *) kind=skills ;; esac
    dest="$HOME/.claude/$kind/$(basename "$p")"
    mkdir -p "$HOME/.claude/$kind"
    if [ -e "$tmp/$p" ]; then rm -rf "$dest" && cp -R "$tmp/$p" "$dest"; else echo "FAILED: $repo has no $p"; fails=$((fails+1)); fi
  done
  rm -rf "$tmp"
}
E=engineering-team/skills; A=engineering/skills
copy_from alirezarezvani/claude-skills $E/code-reviewer $E/email-template-builder $E/epic-design $E/senior-backend \
  $E/senior-frontend $E/senior-fullstack $E/senior-prompt-engineer $E/stripe-integration-expert $A/agent-designer \
  $A/agent-workflow-designer $A/browser-automation $A/database-designer $A/full-page-screenshot $A/mcp-server-builder $A/rag-architect
copy_from affaan-m/ECC skills/api-design skills/fastapi-patterns skills/python-patterns skills/python-testing \
  skills/verification-loop commands/python-review.md commands/fastapi-review.md commands/test-coverage.md \
  agents/planner.md agents/python-reviewer.md agents/fastapi-reviewer.md
copy_from vercel-labs/skills skills/find-skills

# 3. graphify: a command-line tool plus its skill
if command -v uv >/dev/null 2>&1 || [ -x "$HOME/.local/bin/uv" ]; then
  "$(command -v uv || echo "$HOME/.local/bin/uv")" tool install --upgrade graphifyy >/dev/null 2>&1 || { echo "FAILED: graphify"; fails=$((fails+1)); }
elif command -v pipx >/dev/null 2>&1; then
  pipx install graphifyy >/dev/null 2>&1 || pipx upgrade graphifyy >/dev/null 2>&1 || { echo "FAILED: graphify"; fails=$((fails+1)); }
else
  echo "SKIPPED: graphify (install uv or pipx first)"
fi
G=$(command -v graphify || echo "$HOME/.local/bin/graphify")
[ -x "$G" ] && { "$G" install --platform claude >/dev/null 2>&1 || { echo "FAILED: graphify skill"; fails=$((fails+1)); }; }

# 4. agent-browser needs its command-line tool and a browser
if command -v npm >/dev/null 2>&1 && npm i -g agent-browser >/dev/null 2>&1; then
  if [ -x /opt/pw-browsers/chromium ]; then  # cloud sessions: reuse the preinstalled Chromium, saved in Claude's own settings
    python3 - <<'PY' || { echo "FAILED: agent-browser setting"; fails=$((fails+1)); }
import json, os
p = os.path.expanduser("~/.claude/settings.json")
s = json.load(open(p)) if os.path.exists(p) else {}
s.setdefault("env", {})["AGENT_BROWSER_EXECUTABLE_PATH"] = "/opt/pw-browsers/chromium"
json.dump(s, open(p, "w"), indent=2)
PY
  else
    agent-browser install >/dev/null 2>&1 || { echo "FAILED: agent-browser browser download"; fails=$((fails+1)); }
  fi
else
  echo "FAILED: agent-browser (needs npm)"; fails=$((fails+1))
fi

if [ "$fails" -eq 0 ]; then echo "Claude toolkit installed. Start a new Claude Code session to load it."; else echo "$fails step(s) failed, see above."; fi
exit 0  # never block a cloud session from starting
