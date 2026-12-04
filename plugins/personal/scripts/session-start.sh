#!/usr/bin/env bash
# SessionStart hook for the `personal` plugin. Prints one part of the
# always-on core standards so every session gets them, including cloud and
# self-hosted runner sessions that never see the home-directory blocks.
#
# The same hooks/hooks.json serves Claude Code, Codex, and Gemini CLI:
#   Claude Code, Codex  plain stdout becomes context
#   Gemini CLI          stdout must be one JSON object, nothing else

set -euo pipefail

if [ -n "${PLUGIN_ROOT:-}" ]; then
    tool=codex
    home_file="${CODEX_HOME:-$HOME/.codex}/AGENTS.md"
elif [ -n "${GEMINI_PROJECT_DIR:-}" ] && [ -z "${CLAUDE_PLUGIN_ROOT:-}" ]; then
    tool=gemini
    home_file="$HOME/.gemini/GEMINI.md"
else
    tool=claude
    home_file="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/CLAUDE.md"
fi

# Gemini treats empty or non-JSON stdout as a failed hook.
finish_silently() {
    [ "$tool" = "gemini" ] && printf '{}\n'
    exit 0
}

root="${CLAUDE_PLUGIN_ROOT:-${PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}}"
skill_dir="$root/skills/personal-standards"
core="$skill_dir/core.md"
[ -f "$core" ] || finish_silently

# On the Owner's workstation `make install` already puts core.md in each tool's
# home file. Injecting it again would only duplicate it.
if [ -f "$home_file" ] && grep -qF '# >>> personal >>>' "$home_file"; then
    finish_silently
fi

# Claude Code caps each hook's stdout at 10,000 characters and swaps anything
# longer for a 2,000-character preview. core.md is longer than that, so
# hooks.json runs this script once per part and each run prints one slice,
# cut on line boundaries. Claude Code runs a hook list in parallel, so the
# parts can arrive in any order: a part that starts inside a section opens
# with that section's heading marked "(continued)", and hooks.json asks for
# more parts than core needs, so growth can't drop a part unseen.
part="${1:-1}"
max_chars=9000

text=$(awk -v part="$part" -v max="$max_chars" -v dir="$skill_dir" '
    BEGIN { n = 1; size = 0; heading = "" }
    {
        len = length($0) + 1
        if (size > 0 && size + len > max) {
            n++; size = 0
            if (heading != "" && $0 !~ /^## /) {
                cont = heading " (continued)\n\n"
                text[n] = cont
                size = length(cont)
            }
        }
        if ($0 ~ /^## /) heading = $0
        size += len
        text[n] = text[n] $0 "\n"
    }
    END {
        if (part > n) exit
        printf "Gary Rudolph'"'"'s personal standards, part %d of %d, loaded by the personal plugin. The parts may arrive in any order; read them as one document.\n", part, n
        if (part == 1) {
            printf "Wherever they cite ~/Projects/personal/public/standards/<file> and that path\n"
            printf "does not exist on this machine, read %s/standards/<file> instead;\n", dir
            printf "a bare standards file name in core.md (git.md, review.md) lives there too.\n"
        }
        # The "." keeps a part that ends on a blank line whole: $(...) strips
        # trailing newlines, so the shell strips the "." instead.
        printf "\n%s.", text[part]
    }
' "$core")
text="${text%.}"

[ -n "$text" ] || finish_silently

if [ "$tool" = "gemini" ]; then
    command -v python3 >/dev/null 2>&1 || finish_silently
    TEXT="$text" python3 -c 'import json, os; print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": os.environ["TEXT"]}}))'
else
    printf '%s' "$text"
fi
