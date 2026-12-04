#!/usr/bin/env bash
# Installer for agent allowlists: renders one tool-agnostic meta-source JSON
# into tool-specific config files for these harnesses:
#
#   ~/.cursor/permissions.json             (Grok Build desktop, formerly Cursor;
#                                           it still reads ~/.cursor)
#   ~/.grok/managed_config.toml            (Grok Build TUI, `grok`)
#   ~/.gemini/policies/<org>-managed.toml  (Gemini CLI Policy Engine)
#
# Claude Code gets the same rules as org managed settings, rendered by
# agents/org/render.sh from allowlist.jq's claude_permissions; this script
# no longer writes them. Earlier versions also rendered them into each Claude
# config dir's settings.json, and into ~/.cursor/cli-config.json for the
# legacy Cursor CLI (`agent`), so install and uninstall take those entries back
# out (see "Retired targets: clear what earlier versions wrote" below).
#
# permissions.json is JSON and goes through the sidecar / union / passthrough
# machinery below: multiple installers (agerpoint, personal, ...) co-manage one
# shared file. Gemini is different. Its Policy Engine natively loads and
# combines every *.toml in ~/.gemini/policies/, so each installer simply owns
# its own <org>-managed.toml — no sidecars, no user-edit promotion, no
# passthrough. Shell allow entries become `decision = "allow"` rules and shell
# deny entries become higher-priority `decision = "deny"` rules; any other
# *.toml in that directory is never read or touched. Gemini still gets atomic
# writes, .history/ rotation, the WSL dual-pass, and full subcommand parity
# (mcp / webfetch are out of scope for the Gemini policy in v1).
#
# Shell entries reach each target in the form that target reads (the meta holds
# plain command prefixes, `git status`, `rm -rf /`):
#   Grok Build desktop  terminalAllowlist / terminalDenylist: the entry as
#                written. The desktop matches allows as prefixes and ignores
#                terminalDenylist; agents/cursor/hooks/enforce-denylist.sh
#                enforces the denies.
#   Grok TUI     allow: the exact command, `Bash(<entry>)`. deny: `Bash(<entry>)`
#                and `Bash(<entry> *)` (grok_rules in allowlist.jq). grok
#                enforces its own denies in every mode, so it needs no hook.
#   Gemini       allow: the exact command, a `commandRegex` (see gemini_allow_regex
#                in allowlist.jq), so `git log` does not also approve
#                `git log --output=<path>`. deny: the prefix, `commandPrefix`.
# Allows are exact and denies prefixes wherever the harness can say so, as in
# Claude Code's managed settings, the Owner's call of 2026-11-23 (r1.f1).
# MCP entries are `server:tool`: the desktop takes them as written, grok as
# `MCPTool(server__tool)`; Gemini gets none.
#
# When running under WSL, the same files are also rendered into the Windows
# host home (%USERPROFILE%) so that the native (non-WSL) desktop app can read
# them.
# Each Windows-side target gets its own sidecars, .history/ backups, user-edit
# promotion, and guardrail — identical to the Unix-side targets and completely
# independent.
#
# Coexistence is handled by per-org sidecars (.<stem>.<org>-managed.json):
# each installer (agerpoint, personal, ...) writes its own sidecar, the
# renderer unions all of them plus the engineer's own auto-promoted entries
# (.<stem>.user-managed.json) and passthrough keys (.<stem>.passthrough.json).
#
# Backups live in a hidden .history/ subdirectory next to each live file
# (~/.cursor/.history/permissions.json.1, .2, ...; the retired-target cleanup
# backs settings.json and cli-config.json up the same way). Numbering is
# unbounded and per-file; engineer prunes manually or via
# `make clean-allowlists`.
#
# Required env (set by the calling Makefile):
#   ORG               installer identity ("agerpoint", "personal", ...)
#   ALLOWLISTS_SRC    absolute path to the tool-agnostic meta-source JSON
#
# Optional env (defaults shown):
#   CURSOR_DATA_HOME      ~/.cursor
#   CLAUDE_CONFIG_DIRS    ~/.claude   (colon-separated absolute paths; the dirs
#                         whose settings.json install and uninstall clear of
#                         what earlier versions wrote there)
#   GEMINI_DATA_HOME      ~/.gemini   (managed file lives in $GEMINI_DATA_HOME/policies)
#   GROK_DATA_HOME        ~/.grok     (managed file is $GROK_DATA_HOME/managed_config.toml)
#   WIN_HOME              (empty; auto-detected when /proc/version contains
#                         "microsoft" — the WSL Windows host home directory)
#   WIN_CURSOR_DATA_HOME  $WIN_HOME/.cursor   (derived from WIN_HOME)
#   WIN_CLAUDE_DATA_HOME  $WIN_HOME/.claude   (derived from WIN_HOME; cleared
#                         like CLAUDE_CONFIG_DIRS)
#   WIN_GEMINI_DATA_HOME  $WIN_HOME/.gemini   (derived from WIN_HOME)
#   WIN_GROK_DATA_HOME    $WIN_HOME/.grok     (derived from WIN_HOME)
#   MAKEFILE_LABEL        parent-of-ALLOWLISTS_SRC/Makefile
#   RESTORE_N             (restore subcommand) which .history/<file>.<N> to restore
#   RESTORE_FILE          (restore subcommand) restrict to one of:
#                         permissions.json | <org>-managed.toml | managed_config.toml
#                         (default: restore every target that has a matching .N)
#   REMOVE_HISTORY        (uninstall subcommand) skip the interactive prompt:
#                         yes/1 -> remove .history/, no/0 -> keep it. Unset ->
#                         prompt (default KEEP), or auto-keep on a non-TTY stdin.
#
# Requires: jq (any modern version; tested with 1.6+).
#
# Subcommands:
#   install      Render all targets atomically (Unix + Windows if WSL), and
#                clear this $ORG's entries from each retired target.
#                Rotates .history/<file>.N only when bytes change.
#                Idempotent: a second run is a no-op.
#   uninstall    Remove this $ORG's sidecar from each JSON target and re-render
#                (which removes our entries while preserving other orgs',
#                user-managed entries, and passthrough keys), rotate +
#                delete this $ORG's Gemini <org>-managed.toml, and clear
#                each retired target as install does. On success,
#                offers to remove .history/ (inline prompt on /dev/tty,
#                default KEEP). Honors $REMOVE_HISTORY to skip the prompt;
#                with no usable terminal the prompt is skipped and .history/
#                is kept.
#   dry-run      Same as install but no disk writes.
#   status       Per-target report; flags foreign files inside .history/.
#   diff         Show diff between expected (re-render) and live for each target.
#   restore      Copy .history/<file>.<RESTORE_N> back over the live file for
#                all targets (Unix + Windows) whose .N exists -- the JSON
#                file plus the Gemini <org>-managed.toml. RESTORE_FILE
#                restricts to one file, keeping both sides consistent.
#   clean        Remove .history/ subdirectories entirely (explicit nuke knob),
#                the Claude config dirs' included.

set -euo pipefail

# ---------------------------------------------------------------------------
# Required + optional env
# ---------------------------------------------------------------------------

: "${ORG:?ORG must be set}"
: "${ALLOWLISTS_SRC:?ALLOWLISTS_SRC must be set}"
: "${CURSOR_DATA_HOME:=$HOME/.cursor}"
: "${CLAUDE_CONFIG_DIRS:=$HOME/.claude}"
: "${GEMINI_DATA_HOME:=$HOME/.gemini}"
: "${GROK_DATA_HOME:=$HOME/.grok}"
: "${MAKEFILE_LABEL:=${ALLOWLISTS_SRC%/*}/Makefile}"

# Windows-host vars (populated by init_win_home / init_win_dests at runtime)
: "${WIN_HOME:=}"
: "${WIN_CURSOR_DATA_HOME:=}"
: "${WIN_CLAUDE_DATA_HOME:=}"
: "${WIN_GEMINI_DATA_HOME:=}"
: "${WIN_GROK_DATA_HOME:=}"

: "${RESTORE_N:=}"
: "${RESTORE_FILE:=}"
: "${REMOVE_HISTORY:=}"

command -v jq >/dev/null 2>&1 || {
    printf 'error: jq is required by %s (install via your package manager)\n' \
        "$(basename -- "$0")" >&2
    exit 2
}

LOCK_FILE="$CURSOR_DATA_HOME/.allowlists.lock"
LOCK_DIR="$LOCK_FILE.d"
LOCK_ACQUIRED=0

DRY_RUN=0
MODE="install"            # install | uninstall | dry-run | status | diff | restore | clean
ABORTED=0
PT_MODE=""                # dry-run: "dropped", or a file holding the freshly extracted passthrough

# Cross-target accumulators printed at the end of every run.
CONFLICTS=()
NOTES=()

# ---------------------------------------------------------------------------
# WSL / Windows-host detection (mirrors extensions.sh)
# ---------------------------------------------------------------------------

is_wsl() {
    [ -r /proc/version ] && grep -qi microsoft /proc/version 2>/dev/null
}

detect_win_home() {
    is_wsl || return 1
    command -v cmd.exe  >/dev/null 2>&1 || return 1
    command -v wslpath  >/dev/null 2>&1 || return 1

    local userprofile wsl_path
    userprofile=$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r' || true)
    [ -n "$userprofile" ] || return 1

    wsl_path=$(wslpath "$userprofile" 2>/dev/null || true)
    [ -n "$wsl_path" ] && [ -d "$wsl_path" ] || return 1

    printf '%s' "$wsl_path"
}

# Populate $WIN_HOME when running under WSL and it isn't already set.
init_win_home() {
    [ -n "$WIN_HOME" ] && return 0
    is_wsl || return 0
    local detected
    if detected=$(detect_win_home 2>/dev/null); then
        WIN_HOME="$detected"
    else
        printf 'note: WSL detected but Windows host home could not be resolved\n' >&2
        printf '      (cmd.exe interop or wslpath unavailable; Windows-native\n' >&2
        printf '      tools will not see the allowlists until this is fixed)\n' >&2
    fi
}

# Derive WIN_CURSOR_DATA_HOME / WIN_CLAUDE_DATA_HOME / WIN_GEMINI_DATA_HOME
# from WIN_HOME (the Claude one only for the cleanup). Safe to call repeatedly; only sets vars that are empty.
init_win_dests() {
    [ -n "$WIN_HOME" ] || return 0
    : "${WIN_CURSOR_DATA_HOME:=$WIN_HOME/.cursor}"
    : "${WIN_CLAUDE_DATA_HOME:=$WIN_HOME/.claude}"
    : "${WIN_GEMINI_DATA_HOME:=$WIN_HOME/.gemini}"
    : "${WIN_GROK_DATA_HOME:=$WIN_HOME/.grok}"
}

# ---------------------------------------------------------------------------
# Target table
# ---------------------------------------------------------------------------
# Each line: <stem>|<dir>|<kind>
#   stem = filename without .json (e.g. "permissions")
#   dir  = parent directory containing the live file and sidecars
#   kind = cursor_ide  (drives schema translation)

all_targets() {
    printf '%s\n' "permissions|$CURSOR_DATA_HOME|cursor_ide"
    [ -n "$WIN_HOME" ] && printf '%s\n' "permissions|$WIN_CURSOR_DATA_HOME|cursor_ide"
    return 0
}

# The Claude config dirs to clear of what earlier versions rendered: one per
# line, from the colon-separated list (read as text, so a space or glob
# character in a path is kept literally), plus the Windows one under WSL.
claude_dirs() {
    printf '%s\n' "$CLAUDE_CONFIG_DIRS" | tr ':' '\n' | sed '/^$/d'
    [ -n "$WIN_HOME" ] && printf '%s\n' "$WIN_CLAUDE_DATA_HOME"
    return 0
}

# Files earlier versions rendered and this one only clears, one per line as
# <stem>|<dir>|<why>, where <why> says where those rules went:
#   settings.json in each Claude config dir: Claude Code's rules are org
#     managed settings now;
#   ~/.cursor/cli-config.json: the legacy Cursor CLI (`agent`) target was
#     removed when Cursor became Grok Build (2026-12-03).
# Both are {"permissions":{"allow":[...],"deny":[...]}} files.
retired_targets() {
    local dir
    while IFS= read -r dir; do
        printf '%s\n' "settings|$dir|now in managed settings"
    done < <(claude_dirs)
    printf '%s\n' "cli-config|$CURSOR_DATA_HOME|legacy Cursor CLI target removed"
    [ -n "$WIN_HOME" ] && printf '%s\n' "cli-config|$WIN_CURSOR_DATA_HOME|legacy Cursor CLI target removed"
    return 0
}

# The directories retired_targets names, once each.
retired_dirs() {
    retired_targets | cut -d'|' -f2 | awk '!seen[$0]++'
}

# A target-table line for each retired target that still holds this $ORG's
# sidecar, so validate_inputs checks the files the cleanup reads. Not a
# render target: nothing renders these any more.
retired_cleanup_targets() {
    local stem dir why
    while IFS='|' read -r stem dir why; do
        [ -f "$(org_sidecar "$stem" "$dir")" ] && printf '%s\n' "$stem|$dir|retired"
    done < <(retired_targets)
    return 0
}

# Stems-per-directory map, used by foreign-history detection so each
# .history/ dir only flags files that don't belong to any installed target
# under its parent directory, and by the uninstall prompt. A retired target's
# stem counts too: the cleanup writes its backups (settings, cli-config).
stems_in_dir() {
    local target_dir="$1"
    local stem dir kind
    while IFS='|' read -r stem dir kind; do
        [ "$dir" = "$target_dir" ] || continue
        printf '%s\n' "$stem"
    done < <(all_targets; retired_targets)
    return 0
}

# Gemini policy directories (one per side). Unlike the JSON targets there is no
# stem/kind table: each installer owns a single <org>-managed.toml inside the
# policies dir, and the Gemini Policy Engine combines every *.toml it finds
# there. Emits the Unix policies dir, plus the Windows one under WSL.
gemini_dirs() {
    printf '%s\n' "$GEMINI_DATA_HOME/policies"
    [ -n "$WIN_HOME" ] && printf '%s\n' "$WIN_GEMINI_DATA_HOME/policies"
    return 0
}

# ---------------------------------------------------------------------------
# Pretty-print path: $HOME -> ~, %USERPROFILE% -> %USERPROFILE%/...
# ---------------------------------------------------------------------------

pretty_path() {
    local p="$1"
    case "$p" in
        "$HOME"/*) printf '~/%s' "${p#"$HOME"/}" ;;
        *)
            if [ -n "$WIN_HOME" ]; then
                case "$p" in
                    "$WIN_HOME"/*) printf '%%USERPROFILE%%/%s' "${p#"$WIN_HOME"/}" ; return ;;
                    "$WIN_HOME")   printf '%%USERPROFILE%%'                         ; return ;;
                esac
            fi
            printf '%s' "$p"
            ;;
    esac
}

# Returns " [win]" when $dir is under WIN_HOME, else "".
# Append to printf format strings for dual-pass output disambiguation.
side_label() {
    local dir="$1"
    [ -n "$WIN_HOME" ] || return 0
    case "$dir" in
        "$WIN_HOME"/*|"$WIN_HOME") printf ' [win]' ;;
    esac
}

# ---------------------------------------------------------------------------
# Portable advisory lock (mkdir-based; works without flock on macOS).
# ---------------------------------------------------------------------------

release_lock() {
    if [ "$LOCK_ACQUIRED" = "1" ]; then
        rmdir "$LOCK_DIR" 2>/dev/null || true
        LOCK_ACQUIRED=0
    fi
}

acquire_lock() {
    mkdir -p "$(dirname "$LOCK_FILE")"
    local tries=0
    while ! mkdir "$LOCK_DIR" 2>/dev/null; do
        tries=$((tries + 1))
        if [ "$tries" -gt 600 ]; then       # ~30 s at 50 ms per spin
            printf 'error: timed out acquiring lock at %s\n' "$LOCK_DIR" >&2
            printf '       remove the lockdir manually if no other run is in progress\n' >&2
            exit 1
        fi
        sleep 0.05
    done
    LOCK_ACQUIRED=1
    trap release_lock EXIT INT TERM
}

# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

target_path()     { printf '%s/%s.json'                "$2" "$1"; }   # stem dir
org_sidecar()     { printf '%s/.%s.%s-managed.json'    "$2" "$1" "$ORG"; }
user_sidecar()    { printf '%s/.%s.user-managed.json'  "$2" "$1"; }
passthrough_path(){ printf '%s/.%s.passthrough.json'   "$2" "$1"; }
history_dir_of()  { printf '%s/.history'               "$1"; }
history_file()    { printf '%s/.history/%s.json.%s'    "$2" "$1" "$3"; } # stem dir n

# Gemini lives in its own .toml file (no stem/kind, no sidecars).
gemini_file()         { printf '%s/%s-managed.toml'             "$1" "$ORG"; }      # dir
gemini_history_file() { printf '%s/.history/%s-managed.toml.%s' "$1" "$ORG" "$2"; } # dir n

# ---------------------------------------------------------------------------
# Schema translation: meta-source JSON -> tool-specific shape
# ---------------------------------------------------------------------------
# kind = cursor_ide
# Output is canonical (sorted keys, deduped + sorted arrays via `unique`) so
# the diff between two renders of the same inputs is byte-identical.

# The definitions every render shares (shell_norm, meta_check, and the Claude
# Code rules agents/org/render.sh uses) live in allowlist.jq beside this file;
# each jq program below starts with them.
ALLOWLIST_JQ="$(cat "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/allowlist.jq")
"

render_target_schema() {
    local kind="$1" meta="$2"
    case "$kind" in
        cursor_ide)
            jq -S "$ALLOWLIST_JQ"'{
                terminalAllowlist: ((.shell.allow    // []) | map(shell_norm) | unique),
                terminalDenylist:  ((.shell.deny     // []) | map(shell_norm) | unique),
                mcpAllowlist:      ((.mcp.allow      // []) | unique),
                mcpDenylist:       ((.mcp.deny       // []) | unique)
            }' "$meta"
            ;;
        *)
            printf 'render_target_schema: unknown kind %s\n' "$kind" >&2
            return 2
            ;;
    esac
}

# Union N JSON files that are already in the target schema. Permission
# arrays are concatenated then `unique`d so order is deterministic. Kind
# `permissions` is the {"permissions":{"allow","deny"}} shape of the retired
# targets, which the cleanup unions to see what other sidecars still claim.
union_target_schema() {
    local kind="$1"; shift
    case "$kind" in
        cursor_ide)
            jq -s -S 'reduce .[] as $f ({};
                .terminalAllowlist = (((.terminalAllowlist // []) + ($f.terminalAllowlist // [])) | unique) |
                .terminalDenylist  = (((.terminalDenylist  // []) + ($f.terminalDenylist  // [])) | unique) |
                .mcpAllowlist      = (((.mcpAllowlist      // []) + ($f.mcpAllowlist      // [])) | unique) |
                .mcpDenylist       = (((.mcpDenylist       // []) + ($f.mcpDenylist       // [])) | unique)
            )' "$@"
            ;;
        permissions)
            jq -s -S 'reduce .[] as $f ({permissions:{allow:[],deny:[]}};
                .permissions.allow = (((.permissions.allow // []) + ($f.permissions.allow // [])) | unique) |
                .permissions.deny  = (((.permissions.deny  // []) + ($f.permissions.deny  // [])) | unique)
            )' "$@"
            ;;
    esac
}

# Strip the permission keys from a JSON file so what's left is the
# "passthrough" — everything the engineer has at the top level that we
# don't manage (autoRun, ...).
extract_passthrough() {
    local kind="$1" live="$2"
    case "$kind" in
        cursor_ide)
            jq -S 'del(.terminalAllowlist, .terminalDenylist, .mcpAllowlist, .mcpDenylist)' "$live"
            ;;
    esac
}

# True (exit 0) when a passthrough JSON has no top-level keys.
# True when a rendered target has no entries at all: every value is an
# empty list or object, recursively.
render_is_empty() {
    jq -e '[.. | scalars] | length == 0' "$1" >/dev/null 2>&1
}

is_empty_object() {
    local f="$1"
    local n
    n=$(jq 'if type == "object" then (keys | length) else 0 end' "$f" 2>/dev/null || printf '0')
    [ "$n" = "0" ]
}

# ---------------------------------------------------------------------------
# Sidecar discovery
# ---------------------------------------------------------------------------
# All ORG sidecars (including this $ORG's, excluding only the user-managed
# one). The renderer enumerates from disk so uninstall -- which deletes our
# sidecar before re-rendering -- naturally drops our entries.

list_org_sidecars() {
    local stem="$1" dir="$2"
    [ -d "$dir" ] || return 0
    local f base
    while IFS= read -r -d '' f; do
        base=$(basename "$f")
        case "$base" in
            ".$stem.user-managed.json")     continue ;;
            *)                              printf '%s\n' "$f" ;;
        esac
    done < <(find "$dir" -maxdepth 1 \( -type f -o -type l \) -name ".$stem.*-managed.json" -print0 2>/dev/null)
}

# Sidecars from other $ORGs only (used by user-managed promotion when we want
# the "expected without user AND without our org" baseline -- our org's
# sidecar is recomputable from meta and represented by $our_render there).
list_other_org_sidecars() {
    local stem="$1" dir="$2"
    [ -d "$dir" ] || return 0
    local f base
    while IFS= read -r -d '' f; do
        base=$(basename "$f")
        case "$base" in
            ".$stem.${ORG}-managed.json")  continue ;;
            ".$stem.user-managed.json")     continue ;;
            *)                              printf '%s\n' "$f" ;;
        esac
    done < <(find "$dir" -maxdepth 1 \( -type f -o -type l \) -name ".$stem.*-managed.json" -print0 2>/dev/null)
}

# ---------------------------------------------------------------------------
# Render pipeline: sidecars + user + passthrough -> target schema bytes
# ---------------------------------------------------------------------------
# Reads org sidecars from disk. If an EXTRA fifth argument is passed
# (typically our meta-derived render for the dry-run path where we haven't
# written our sidecar yet), it is treated as an additional org-managed
# input.  Caller is responsible for choosing whether to include our org's
# contribution: install/dry-run pass it through; uninstall/status/diff
# rely only on what's on disk.

render_one_target() {
    local stem="$1" dir="$2" kind="$3" out="$4" extra="${5:-}" exclude_ours="${6:-}"

    local args=()
    [ -n "$extra" ] && [ -f "$extra" ] && args+=("$extra")

    local sidecar
    while IFS= read -r sidecar; do
        [ -n "$sidecar" ] || continue
        # Skip our own on-disk sidecar when an extra render supersedes it
        # OR when the caller explicitly wants to render "as if uninstalled".
        if [ -n "$extra" ] || [ "$exclude_ours" = "1" ]; then
            case "$(basename "$sidecar")" in
                ".$stem.${ORG}-managed.json") continue ;;
            esac
        fi
        args+=("$sidecar")
    done < <(list_org_sidecars "$stem" "$dir")

    local user_file
    user_file=$(user_sidecar "$stem" "$dir")
    [ -f "$user_file" ] && args+=("$user_file")

    local merged
    merged=$(mktemp)
    if [ "${#args[@]}" -eq 0 ]; then
        # No sidecars and no user-managed -- render an empty target-schema doc.
        printf '{}\n' > "$merged"
    else
        union_target_schema "$kind" "${args[@]}" > "$merged"
    fi

    # Layer the passthrough on top: merged wins for overlapping keys
    # (passthrough is only supposed to carry NON-permission keys, so there
    # should be no conflict; merged-wins is the defensive choice).
    local pt
    pt=$(passthrough_path "$stem" "$dir")
    if [ "$PT_MODE" = "dropped" ]; then
        pt=""
    elif [ -n "$PT_MODE" ] && [ -f "$PT_MODE" ]; then
        pt="$PT_MODE"
    fi
    if [ -n "$pt" ] && [ -f "$pt" ]; then
        jq -s -S '.[0] * .[1]' "$pt" "$merged" > "$out"
    else
        jq -S '.' "$merged" > "$out"
    fi
    rm -f "$merged"
}

# ---------------------------------------------------------------------------
# User-managed sidecar promotion
# ---------------------------------------------------------------------------
# Compares the live file against an "expected without user" render and
# captures any permission entries the engineer added by hand into
# .<stem>.user-managed.json. Also refreshes .<stem>.passthrough.json from
# whatever non-permission top-level keys the live file currently has.

promote_user_edits() {
    local stem="$1" dir="$2" kind="$3"
    local live
    live=$(target_path "$stem" "$dir")
    PT_MODE=""
    [ -f "$live" ] || return 0

    # 1) Refresh the passthrough sidecar from live (idempotent).
    local pt new_pt
    pt=$(passthrough_path "$stem" "$dir")
    new_pt=$(mktemp)
    if ! extract_passthrough "$kind" "$live" > "$new_pt" || [ ! -s "$new_pt" ]; then
        printf 'error: could not read %s; left untouched.\n' "$(pretty_path "$live")" >&2
        rm -f "$new_pt"
        return 1
    fi

    local should_write_pt=0
    if is_empty_object "$new_pt"; then
        # The live file (already validated) holds nothing unmanaged, so a
        # passthrough from an earlier run is stale: drop it, or a setting the
        # engineer removed (say defaultMode: bypassPermissions) comes back.
        if [ -f "$pt" ]; then
            if [ "$DRY_RUN" = "1" ]; then
                PT_MODE=dropped  # preview as if it were gone; touch nothing
            else
                rm -f -- "$pt" || { rm -f "$new_pt"; return 1; }
            fi
        fi
    elif [ ! -f "$pt" ] || ! cmp -s "$new_pt" "$pt"; then
        should_write_pt=1
        if [ "$DRY_RUN" = "1" ]; then
            PT_MODE=$(mktemp)            # preview with what install would write
            cp -- "$new_pt" "$PT_MODE"
        fi
    fi
    if [ "$should_write_pt" = "1" ] && [ "$DRY_RUN" != "1" ]; then
        atomic_write "$pt" "$new_pt" || { rm -f "$new_pt"; return 1; }
    fi
    rm -f "$new_pt"

    # 2) Compute what live WOULD be without user-managed entries.
    # Baseline is what this org rendered last time (its on-disk sidecar), so an
    # entry removed from the meta is not mistaken for a user edit. Only on
    # first install, with no sidecar yet, does the meta render stand in.
    local our_render expected_no_user our_sidecar
    our_render=$(mktemp)
    expected_no_user=$(mktemp)
    our_sidecar=$(org_sidecar "$stem" "$dir")
    if [ -f "$our_sidecar" ]; then
        cp -- "$our_sidecar" "$our_render"
    else
        if ! render_target_schema "$kind" "$ALLOWLISTS_SRC" > "$our_render" \
            || ! jq -s -e 'length == 1 and (.[0] | type) == "object"' "$our_render" >/dev/null 2>&1; then
            printf 'error: rendering %s failed; %s left untouched.\n' \
                "$(pretty_path "$ALLOWLISTS_SRC")" "$(pretty_path "$live")" >&2
            rm -f "$our_render" "$expected_no_user"
            return 1
        fi
    fi

    local args=("$our_render")
    local other
    while IFS= read -r other; do
        [ -n "$other" ] && args+=("$other")
    done < <(list_other_org_sidecars "$stem" "$dir")

    if ! union_target_schema "$kind" "${args[@]}" > "$expected_no_user" || [ ! -s "$expected_no_user" ]; then
        printf 'error: could not merge sidecars for %s; left untouched.\n' "$(pretty_path "$live")" >&2
        rm -f "$our_render" "$expected_no_user"
        return 1
    fi
    rm -f "$our_render"

    # 3) Diff live against expected; merge new entries into user sidecar.
    local user_file user_in user_out
    user_file=$(user_sidecar "$stem" "$dir")
    user_in=$(mktemp)
    user_out=$(mktemp)
    if [ -f "$user_file" ]; then
        cp "$user_file" "$user_in"
    else
        printf '{}\n' > "$user_in"
    fi

    case "$kind" in
        cursor_ide)
            jq -s -S '
                .[0] as $live | .[1] as $exp | .[2] as $u |
                {
                    terminalAllowlist: ((($u.terminalAllowlist // []) + (($live.terminalAllowlist // []) - ($exp.terminalAllowlist // []))) | unique),
                    terminalDenylist:  ((($u.terminalDenylist  // []) + (($live.terminalDenylist  // []) - ($exp.terminalDenylist  // []))) | unique),
                    mcpAllowlist:      ((($u.mcpAllowlist      // []) + (($live.mcpAllowlist      // []) - ($exp.mcpAllowlist      // []))) | unique),
                    mcpDenylist:       ((($u.mcpDenylist       // []) + (($live.mcpDenylist       // []) - ($exp.mcpDenylist       // []))) | unique)
                }
                | with_entries(select(.value | length > 0))
            ' "$live" "$expected_no_user" "$user_in" > "$user_out"
            ;;
    esac
    rm -f "$expected_no_user" "$user_in"
    if [ ! -s "$user_out" ] || ! jq -e 'type == "object"' "$user_out" >/dev/null 2>&1; then
        printf 'error: could not compute user edits for %s; left untouched.\n' "$(pretty_path "$live")" >&2
        rm -f "$user_out"
        return 1
    fi

    # 4) Persist user-sidecar iff it has any content (skip empty {}/empty arrays).
    local total
    case "$kind" in
        cursor_ide)
            total=$(jq '[(.terminalAllowlist // []), (.terminalDenylist // []), (.mcpAllowlist // []), (.mcpDenylist // [])] | map(length) | add // 0' "$user_out")
            ;;
    esac

    if [ "$total" != "0" ]; then
        if [ "$DRY_RUN" != "1" ]; then
            if [ ! -f "$user_file" ] || ! cmp -s "$user_out" "$user_file"; then
                atomic_write "$user_file" "$user_out" || {
                    printf 'error: could not write %s; left untouched.\n' "$(pretty_path "$user_file")" >&2
                    rm -f "$user_out"
                    return 1
                }
            fi
        fi
    fi
    rm -f "$user_out"
}

# ---------------------------------------------------------------------------
# History rotation (.history/<stem>.json.N, unbounded, per-file counters)
# ---------------------------------------------------------------------------

rotate_history() {
    local stem="$1" dir="$2"
    local live
    live=$(target_path "$stem" "$dir")
    [ -f "$live" ] || return 0       # nothing to back up (first install)

    local hist
    hist=$(history_dir_of "$dir")
    mkdir -p "$hist"

    # Find max existing .N for this stem, then shift each down (N -> N+1).
    local max=0 entry n
    while IFS= read -r entry; do
        n="${entry##*.}"
        case "$n" in
            ''|*[!0-9]*) continue ;;
        esac
        [ "$n" -gt "$max" ] && max="$n"
    done < <(find "$hist" -maxdepth 1 -name "$stem.json.[0-9]*" -type f 2>/dev/null)

    local i src dst
    i="$max"
    while [ "$i" -ge 1 ]; do
        src="$hist/$stem.json.$i"
        dst="$hist/$stem.json.$((i+1))"
        # A link at the destination would take the backup into its target.
        if [ -f "$src" ]; then
            if [ -L "$dst" ]; then rm -f -- "$dst"; fi
            mv -- "$src" "$dst"
        fi
        i=$((i - 1))
    done

    # Every regular .N moved up, so whatever still sits at .1 (a symlink, a
    # dangling link) is not a backup: replace it rather than write through it.
    rm -f -- "$hist/$stem.json.1"
    cp -- "$live" "$hist/$stem.json.1"
}

# ---------------------------------------------------------------------------
# Atomic write
# ---------------------------------------------------------------------------

atomic_write() {
    local target="$1" source="$2"
    local tmp="${target}.tmp.$$"
    mkdir -p "$(dirname "$target")" || return 1
    # Callers run with errexit off, so check each step: rename only a
    # complete copy, and never leave a partial temp file behind.
    if cp -- "$source" "$tmp" && cmp -s "$source" "$tmp" && mv -- "$tmp" "$target"; then
        return 0
    fi
    rm -f -- "$tmp"
    return 1
}

# ---------------------------------------------------------------------------
# First-install conflict guardrail
# ---------------------------------------------------------------------------
# If .history/<stem>.json.1 already exists but we never wrote a sidecar for
# this $ORG, somebody else has been managing this file (or the engineer
# pre-seeded .history/ by hand). Warn and abort rather than silently
# overwriting the live file.

guardrail_first_install() {
    local stem="$1" dir="$2"
    local hist1 live
    hist1=$(history_file "$stem" "$dir" 1)
    live=$(target_path "$stem" "$dir")
    # Trip only on a live file that no sidecar explains (any org's, the
    # user-managed one, or the passthrough). History alone does not count:
    # uninstall keeps .history/, and it is shared between orgs.
    if [ -f "$hist1" ] && [ -f "$live" ] && ! has_any_sidecar "$stem" "$dir"; then
        printf 'error: %s exists with history %s but no sidecar explains it.\n' \
            "$(pretty_path "$live")" "$(pretty_path "$hist1")" >&2
        printf '       refusing to overwrite a live file we did not install previously.\n' >&2
        printf '       to proceed: remove %s and re-run, or restore the previous\n' \
            "$(pretty_path "$hist1")" >&2
        printf '       file with `make restore-allowlists N=1`.\n' >&2
        ABORTED=1
        return 1
    fi
    return 0
}

# The sidecars the renderer reads: every org's and the user-managed one
# (`.<stem>.*-managed.json`) plus the passthrough. Backups or stray files that
# happen to match `.<stem>.*.json` are not ours and explain nothing.
list_consumed_sidecars() {
    local stem="$1" dir="$2"
    [ -d "$dir" ] || return 0
    find "$dir" -maxdepth 1 \( -type f -o -type l \) \( -name ".$stem.*-managed.json" -o -name ".$stem.passthrough.json" \) -print0 2>/dev/null
}

has_any_sidecar() {
    local stem="$1" dir="$2" f
    while IFS= read -r -d '' f; do
        return 0
    done < <(list_consumed_sidecars "$stem" "$dir")
    return 1
}

# ---------------------------------------------------------------------------
# Input validation: nothing is written unless every live file and sidecar parses
# ---------------------------------------------------------------------------

# The meta must render for every target before any target is written, so a
# meta one target rejects leaves the other targets as they were. It must also
# render as Claude Code's managed settings (agents/org/render.sh), which stop
# on a malformed mcp entry the desktop form would pass through as written.
validate_meta() {
    if ! jq "$ALLOWLIST_JQ"'meta_check' "$ALLOWLISTS_SRC" >/dev/null; then
        printf 'error: %s is not in the allowlist format (agents/allowlists/README.md); nothing was written.\n' \
            "$(pretty_path "$ALLOWLISTS_SRC")" >&2
        ABORTED=1
        return 1
    fi
    if ! render_target_schema cursor_ide "$ALLOWLISTS_SRC" >/dev/null; then
        printf 'error: rendering %s for cursor_ide failed; nothing was written.\n' \
            "$(pretty_path "$ALLOWLISTS_SRC")" >&2
        ABORTED=1
        return 1
    fi
    if ! jq "$ALLOWLIST_JQ"'grok_rules' "$ALLOWLISTS_SRC" >/dev/null; then
        printf 'error: %s does not render as grok rules; nothing was written.\n' \
            "$(pretty_path "$ALLOWLISTS_SRC")" >&2
        ABORTED=1
        return 1
    fi
    if ! jq "$ALLOWLIST_JQ"'claude_permissions' "$ALLOWLISTS_SRC" >/dev/null; then
        printf 'error: %s does not render as the Claude Code managed settings; nothing was written.\n' \
            "$(pretty_path "$ALLOWLISTS_SRC")" >&2
        ABORTED=1
        return 1
    fi
}

validate_inputs() {
    local stem dir kind f bad=0 live shape
    while IFS='|' read -r stem dir kind; do
        [ -d "$dir" ] || continue
        live=$(target_path "$stem" "$dir")
        case "$kind" in
            cursor_ide)
                shape='(.terminalAllowlist, .terminalDenylist, .mcpAllowlist, .mcpDenylist) | select(. != null and type != "array")' ;;
            *)
                shape='(.permissions | select(. != null and type != "object")), (.permissions.allow?, .permissions.deny? | select(. != null and type != "array"))' ;;
        esac
        while IFS= read -r -d '' f; do
            if [ ! -s "$f" ]; then
                printf 'error: %s is empty (0 bytes); nothing was written.\n       delete it, or restore the last good copy with `make restore-allowlists N=1`.\n' "$(pretty_path "$f")" >&2
                bad=1
            elif ! jq empty "$f" >/dev/null 2>&1; then
                printf 'error: %s is not valid JSON; nothing was written.\n' "$(pretty_path "$f")" >&2
                jq empty "$f" >&2 2>&1 || true
                bad=1
            elif ! jq -s -e 'length == 1 and (.[0] | type) == "object"' "$f" >/dev/null 2>&1; then
                printf 'error: %s must hold exactly one JSON object; nothing was written.\n' "$(pretty_path "$f")" >&2
                bad=1
            elif [ "$f" = "$live" ] && [ -n "$(jq -c "$shape" "$f" 2>/dev/null)" ]; then
                printf 'error: %s has a permission list that is not an array; nothing was written.\n' "$(pretty_path "$f")" >&2
                bad=1
            fi
        done < <({ [ -f "$live" ] && printf '%s\0' "$live"; list_consumed_sidecars "$stem" "$dir"; } || true)
    done < <(all_targets; retired_cleanup_targets)
    if [ "$bad" = "1" ]; then
        ABORTED=1
        return 1
    fi
}

# ---------------------------------------------------------------------------
# Foreign-file detection inside .history/ (read-only; informational only)
# ---------------------------------------------------------------------------

note_foreign_history_files() {
    local dir="$1"
    local hist
    hist=$(history_dir_of "$dir")
    [ -d "$hist" ] || return 0

    local stems=()
    local s
    while IFS= read -r s; do
        [ -n "$s" ] && stems+=("$s")
    done < <(stems_in_dir "$dir")

    local entry name matched ok_pat
    while IFS= read -r -d '' entry; do
        name=$(basename "$entry")
        matched=0
        for s in "${stems[@]}"; do
            ok_pat="$s.json.[0-9]*"
            case "$name" in
                $ok_pat) matched=1; break ;;
            esac
        done
        if [ "$matched" = "0" ]; then
            NOTES+=("foreign file in $(pretty_path "$hist"): $name")
        fi
    done < <(find "$hist" -maxdepth 1 -type f -print0 2>/dev/null)
}

# ---------------------------------------------------------------------------
# Per-target install/uninstall/dry-run
# ---------------------------------------------------------------------------

write_org_sidecar() {
    local sidecar="$1" render="$2"
    [ "$DRY_RUN" = "1" ] && return 0
    if [ ! -f "$sidecar" ] || ! cmp -s "$render" "$sidecar"; then
        atomic_write "$sidecar" "$render"
    fi
}

apply_one_target() {
    local stem="$1" dir="$2" kind="$3"
    local live pretty label
    live=$(target_path "$stem" "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")

    guardrail_first_install "$stem" "$dir" || return 1

    # Render from the meta first, and by exit status: a meta with valid JSON
    # followed by garbage can print a render and still fail. Nothing, promotion
    # included, may write before this passes. (`|| ABORTED=1` in the caller
    # turns errexit off in here, so every step is checked by hand.)
    local our_render sidecar
    our_render=$(mktemp)
    if ! render_target_schema "$kind" "$ALLOWLISTS_SRC" > "$our_render" \
        || ! jq -s -e 'length == 1 and (.[0] | type) == "object"' "$our_render" >/dev/null 2>&1; then
        printf 'error: rendering %s from %s failed; %s left untouched.\n' \
            "$pretty" "$(pretty_path "$ALLOWLISTS_SRC")" "$pretty" >&2
        rm -f "$our_render"
        return 1
    fi

    # Promote user manual edits before re-rendering.
    if ! promote_user_edits "$stem" "$dir" "$kind"; then
        rm -f "$our_render"
        return 1
    fi

    sidecar=$(org_sidecar "$stem" "$dir")

    # Render the full union for the live file (pass our_render as extra so
    # dry-run sees our contribution even when the sidecar isn't on disk yet).
    local proposed
    proposed=$(mktemp)
    render_one_target "$stem" "$dir" "$kind" "$proposed" "$our_render"
    if [ -n "$PT_MODE" ] && [ "$PT_MODE" != "dropped" ]; then rm -f -- "$PT_MODE"; fi
    PT_MODE=""
    if [ ! -s "$proposed" ] || ! jq empty "$proposed" >/dev/null 2>&1; then
        printf 'error: merging %s failed; left untouched.\n' "$pretty" >&2
        rm -f "$proposed" "$our_render"
        return 1
    fi

    if [ -f "$live" ] && cmp -s "$proposed" "$live"; then
        if ! write_org_sidecar "$sidecar" "$our_render"; then
            printf 'error: could not update sidecar %s; rerun install.\n' "$(pretty_path "$sidecar")" >&2
            rm -f "$proposed" "$our_render"
            return 1
        fi
        printf '%-50s = no change (idempotent)%s\n' "$pretty" "$label"
        rm -f "$proposed" "$our_render"
        return 0
    fi

    if [ "$DRY_RUN" = "1" ]; then
        rm -f "$our_render"
        if [ -f "$live" ]; then
            printf '%-50s ~ would re-render (%d bytes)%s\n' "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
        else
            printf '%-50s + would create (%d bytes)%s\n'    "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
        fi
        rm -f "$proposed"
        return 0
    fi

    # A failed backup or write returns before the sidecar moves, so the
    # baseline still describes what the live file holds.
    if { [ ! -f "$live" ] || rotate_history "$stem" "$dir"; } \
        && atomic_write "$live" "$proposed"; then
        :
    else
        printf 'error: could not write %s; sidecar not updated.\n' "$pretty" >&2
        rm -f "$proposed" "$our_render"
        return 1
    fi
    # The sidecar is the next run's baseline for "what we rendered": record it
    # only once the live file it describes is in place.
    if ! write_org_sidecar "$sidecar" "$our_render"; then
        printf 'error: wrote %s but not its sidecar %s; rerun install.\n' "$pretty" "$(pretty_path "$sidecar")" >&2
        rm -f "$proposed" "$our_render"
        return 1
    fi
    rm -f "$proposed" "$our_render"

    if [ -f "$live" ]; then
        printf '%-50s + wrote (%d bytes)%s\n' "$pretty" "$(wc -c < "$live" | tr -d ' ')" "$label"
    fi
}

remove_one_target() {
    local stem="$1" dir="$2" kind="$3"
    local live pretty sidecar label
    live=$(target_path "$stem" "$dir")
    pretty=$(pretty_path "$live")
    sidecar=$(org_sidecar "$stem" "$dir")
    label=$(side_label "$dir")

    if [ ! -f "$sidecar" ] && [ ! -f "$live" ]; then
        printf '%-50s = nothing to remove%s\n' "$pretty" "$label"
        return 0
    fi

    # Promote any pending user edits before we drop our sidecar.
    promote_user_edits "$stem" "$dir" "$kind" || return 1

    if [ -f "$sidecar" ]; then
        if [ "$DRY_RUN" = "1" ]; then
            printf '%-50s - would remove sidecar %s%s\n' "$pretty" "$(pretty_path "$sidecar")" "$label"
        else
            rm -f -- "$sidecar"
            printf '%-50s - removed sidecar %s%s\n' "$pretty" "$(pretty_path "$sidecar")" "$label"
        fi
    fi

    # Re-render without our sidecar. When nothing else feeds this file (no
    # other org, user-managed, or passthrough sidecar) and the rendering has
    # no entries left, the file only ever held our contribution: remove it,
    # so uninstall leaves no empty permission files behind.
    local proposed
    proposed=$(mktemp)
    render_one_target "$stem" "$dir" "$kind" "$proposed" "" "1"

    if [ -f "$live" ] && ! has_any_sidecar "$stem" "$dir" && render_is_empty "$proposed"; then
        rm -f "$proposed"
        if [ "$DRY_RUN" = "1" ]; then
            printf '%-50s - would remove (only held %s entries)%s\n' "$pretty" "$ORG" "$label"
            return 0
        fi
        rotate_history "$stem" "$dir"
        rm -f -- "$live"
        printf '%-50s - removed (only held %s entries)%s\n' "$pretty" "$ORG" "$label"
        return 0
    fi

    if [ -f "$live" ] && cmp -s "$proposed" "$live"; then
        rm -f "$proposed"
        return 0
    fi

    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s ~ would re-render without %s%s\n' "$pretty" "$ORG" "$label"
        rm -f "$proposed"
        return 0
    fi

    [ -f "$live" ] && rotate_history "$stem" "$dir"
    atomic_write "$live" "$proposed"
    rm -f "$proposed"
    printf '%-50s ~ re-rendered without %s%s\n' "$pretty" "$ORG" "$label"
}

# ---------------------------------------------------------------------------
# Status / diff / restore / clean
# ---------------------------------------------------------------------------

status_one_target() {
    local stem="$1" dir="$2" kind="$3"
    local live pretty sidecar label
    live=$(target_path "$stem" "$dir")
    pretty=$(pretty_path "$live")
    sidecar=$(org_sidecar "$stem" "$dir")
    label=$(side_label "$dir")

    if [ ! -f "$live" ]; then
        printf '%-50s -- not installed%s\n' "$pretty" "$label"
        return 0
    fi

    local proposed
    proposed=$(mktemp)
    render_one_target "$stem" "$dir" "$kind" "$proposed"

    local marker entries bytes
    bytes=$(wc -c < "$live" | tr -d ' ')
    case "$kind" in
        cursor_ide)
            entries=$(jq '[(.terminalAllowlist // []), (.terminalDenylist // []), (.mcpAllowlist // []), (.mcpDenylist // [])] | map(length) | add' "$live")
            ;;
    esac
    if cmp -s "$proposed" "$live"; then
        marker="OK current"
    else
        marker="~ drift"
    fi

    local sidecar_note=""
    [ -f "$sidecar" ] && sidecar_note=" (${ORG} sidecar present)"
    printf '%-50s %s (%s bytes, %s entries)%s%s\n' "$pretty" "$marker" "$bytes" "$entries" "$sidecar_note" "$label"
    rm -f "$proposed"
}

diff_one_target() {
    local stem="$1" dir="$2" kind="$3"
    local live pretty label
    live=$(target_path "$stem" "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")

    local proposed
    proposed=$(mktemp)
    render_one_target "$stem" "$dir" "$kind" "$proposed"

    if [ ! -f "$live" ]; then
        printf '%-50s + would create (%s bytes)%s\n' "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
        rm -f "$proposed"
        return 0
    fi
    if cmp -s "$proposed" "$live"; then
        printf '%-50s = match%s\n' "$pretty" "$label"
        rm -f "$proposed"
        return 0
    fi

    printf '%s ~ differs:%s\n' "$pretty" "$label"
    diff -u "$live" "$proposed" || true
    rm -f "$proposed"
}

restore_one_target() {
    local stem="$1" dir="$2" kind="$3" n="$4"
    local live pretty src label
    live=$(target_path "$stem" "$dir")
    pretty=$(pretty_path "$live")
    src=$(history_file "$stem" "$dir" "$n")
    label=$(side_label "$dir")

    if [ ! -f "$src" ]; then
        printf '%-50s ! .history/%s.json.%s not found; skipping%s\n' \
            "$pretty" "$stem" "$n" "$label"
        return 0
    fi

    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s ~ would restore from %s%s\n' "$pretty" "$(pretty_path "$src")" "$label"
        return 0
    fi

    # Snapshot the source into a temp file BEFORE rotating — rotate_history
    # shifts .N→.N+1, which overwrites the path at $src with new content
    # (the live file), making the original backup unreachable via $src.
    local snap
    snap=$(mktemp)
    cp -- "$src" "$snap"

    # Rotate the current live BEFORE replacing it so the restore itself is reversible.
    [ -f "$live" ] && rotate_history "$stem" "$dir"
    atomic_write "$live" "$snap"
    rm -f "$snap"
    printf '%-50s + restored from %s%s\n' "$pretty" "$(pretty_path "$src")" "$label"
}

clean_one_dir() {
    local dir="$1"
    local hist
    hist=$(history_dir_of "$dir")
    [ -d "$hist" ] || return 0
    local pretty
    pretty=$(pretty_path "$hist")
    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s - would remove .history/\n' "$pretty"
    else
        rm -rf -- "$hist"
        printf '%-50s - removed .history/\n' "$pretty"
        # A dir we created only for rendered files (~/.gemini/policies, a
        # ~/.grok that grok itself never used) goes too, when it is empty.
        case "$dir" in
            */policies) rmdir "$dir" "$(dirname "$dir")" 2>/dev/null || true ;;
            "$GROK_DATA_HOME"|"$WIN_GROK_DATA_HOME") rmdir "$dir" 2>/dev/null || true ;;
        esac
    fi
}

# True (exit 0) when some OTHER org's sidecar still manages a target in $dir.
# Used to warn before removing the shared .history/ on uninstall.
dir_has_other_org_sidecars() {
    local dir="$1" stem
    while IFS= read -r stem; do
        [ -n "$stem" ] || continue
        [ -n "$(list_other_org_sidecars "$stem" "$dir")" ] && return 0
    done < <(stems_in_dir "$dir"; printf '%s\n' "$GROK_STEM")
    return 1
}

# After a successful uninstall, offer to remove the leftover .history/ dirs.
# Default is KEEP. $REMOVE_HISTORY skips the prompt. When unset, prompt inline
# on the controlling terminal (/dev/tty) -- not stdout/stderr -- so it pauses
# correctly even when invoked from `make` (which can buffer or redirect the
# recipe's streams). With no usable terminal (CI, pipes) the prompt is skipped
# and .history/ is kept.
maybe_remove_history_on_uninstall() {
    local dirs=() seen="" stem dir kind hist gdir
    while IFS='|' read -r stem dir kind; do
        case "$seen" in *"|$dir|"*) continue ;; esac
        seen="$seen|$dir|"
        hist=$(history_dir_of "$dir")
        [ -d "$hist" ] && dirs+=("$dir")
    done < <(all_targets)
    while IFS= read -r gdir; do
        case "$seen" in *"|$gdir|"*) continue ;; esac
        seen="$seen|$gdir|"
        hist=$(history_dir_of "$gdir")
        [ -d "$hist" ] && dirs+=("$gdir")
    done < <(gemini_dirs; grok_dirs; retired_dirs)

    [ "${#dirs[@]}" -gt 0 ] || return 0

    local decision=""
    case "$REMOVE_HISTORY" in
        1|y|Y|yes|YES) decision="remove" ;;
        0|n|N|no|NO)   decision="keep" ;;
        *)
            if [ -r /dev/tty ] && [ -w /dev/tty ]; then
                # Drive both the message and the read off /dev/tty so the
                # prompt renders inline and waits, regardless of how make
                # wired stdout/stderr.
                {
                    printf '\nUninstall complete. Backup history still exists in:\n'
                    for dir in "${dirs[@]}"; do
                        printf '  %s\n' "$(pretty_path "$(history_dir_of "$dir")")"
                    done
                    for dir in "${dirs[@]}"; do
                        if dir_has_other_org_sidecars "$dir"; then
                            printf 'warning: %s also holds backups for other installers; removing it discards those too.\n' \
                                "$(pretty_path "$(history_dir_of "$dir")")"
                        fi
                    done
                } > /dev/tty
                local reply=""
                read -r -p 'Remove backup history (.history/)? [y/N] ' reply < /dev/tty 2> /dev/tty || reply=""
                case "$reply" in
                    y|Y|yes|YES) decision="remove" ;;
                    *)           decision="keep" ;;
                esac
            else
                decision="keep"
            fi
            ;;
    esac

    if [ "$decision" = "remove" ]; then
        for dir in "${dirs[@]}"; do
            clean_one_dir "$dir"
        done
    else
        printf '%-50s = kept .history/ (backups preserved)\n' "(uninstall)"
    fi
}

# ---------------------------------------------------------------------------
# Retired targets: clear what earlier versions wrote
# ---------------------------------------------------------------------------
# Earlier versions rendered the allowlist into files this one no longer
# writes (retired_targets): each Claude config dir's settings.json, now org
# managed settings, and ~/.cursor/cli-config.json, the legacy Cursor CLI.
# Install and uninstall take this $ORG's entries back out of every retired
# target that still has our .<stem>.<org>-managed.json:
#   - the sidecar is the baseline: an entry in it leaves the file unless
#     another org's sidecar or the user-managed one also holds it;
#   - everything else in the file stays, in its order: the user's own
#     entries (promoted or not), other orgs' entries, every other key;
#   - the sidecar goes. Once no other org's sidecar for that file is left, so
#     do the user-managed and passthrough ones, which only fed the render, and
#     a permission list (or permissions object) the cleanup emptied.
# The file is backed up to .history/ before it changes. With no sidecar of
# ours a target is left alone, so a second run is a no-op.

# Writes <stem>.json without this $ORG's entries to $3 and prints how many
# entries that removes. $4 is 1 when no other org's sidecar for it is left.
retired_strip() {
    local stem="$1" dir="$2" out="$3" alone="$4"
    local live ours keep f n
    live=$(target_path "$stem" "$dir")
    ours=$(org_sidecar "$stem" "$dir")
    keep=$(mktemp)
    local claimed=()
    while IFS= read -r f; do
        [ -n "$f" ] && claimed+=("$f")
    done < <(list_other_org_sidecars "$stem" "$dir")
    f=$(user_sidecar "$stem" "$dir")
    [ -f "$f" ] && claimed+=("$f")
    if [ "${#claimed[@]}" -gt 0 ]; then
        union_target_schema permissions "${claimed[@]}" > "$keep" || { rm -f "$keep"; return 1; }
    else
        printf '{"permissions":{"allow":[],"deny":[]}}\n' > "$keep"
    fi
    # $gone: ours and nobody else's. A list loses only those entries; with
    # $alone, a list or permissions object this emptied goes too.
    local alone_json=false
    [ "$alone" = "1" ] && alone_json=true
    if ! jq --slurpfile ours "$ours" --slurpfile keep "$keep" --argjson alone "$alone_json" '
        def strip($l):
            (($ours[0].permissions[$l] // []) - ($keep[0].permissions[$l] // [])) as $gone
            | if (.permissions | type) == "object" and (.permissions[$l] | type) == "array"
              then (.permissions[$l] | length) as $was
                   | .permissions[$l] |= map(select(IN($gone[]; .) | not))
                   | if $alone and $was > 0 and (.permissions[$l] | length) == 0
                     then del(.permissions[$l]) else . end
              else . end;
        . as $before
        | strip("allow") | strip("deny")
        | if $alone and (.permissions | type) == "object" and (.permissions | length) == 0
             and ($before.permissions | length) > 0
          then del(.permissions) else . end
        ' "$live" > "$out"; then
        rm -f "$keep"
        return 1
    fi
    rm -f "$keep"
    n=$(jq -n --slurpfile a "$live" --slurpfile b "$out" '
        [($a[0].permissions.allow? // []), ($a[0].permissions.deny? // [])] as [$aa, $ad]
        | [($b[0].permissions.allow? // []), ($b[0].permissions.deny? // [])] as [$ba, $bd]
        | (($aa | length) - ($ba | length)) + (($ad | length) - ($bd | length))') || return 1
    printf '%s\n' "$n"
}

# True when some other org's sidecar for <stem> is still in <dir>.
retired_shared() {
    [ -n "$(list_other_org_sidecars "$1" "$2")" ]
}

clear_retired() {
    local stem="$1" dir="$2" why="$3"
    local live ours pretty label alone=1 n=0 new="" drop_file=0 f
    live=$(target_path "$stem" "$dir")
    ours=$(org_sidecar "$stem" "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")
    [ -f "$ours" ] || return 0
    retired_shared "$stem" "$dir" && alone=0
    # With no live file, the user-managed sidecar is the only copy of the
    # user's own entries: keep it, and the passthrough with it.
    local keep_feed=0
    [ "$alone" = "1" ] && [ ! -f "$live" ] && keep_feed=1

    if [ -f "$live" ]; then
        new=$(mktemp)
        if ! n=$(retired_strip "$stem" "$dir" "$new" "$alone"); then
            printf 'error: could not compute %s without %s entries; left untouched.\n' "$pretty" "$ORG" >&2
            rm -f "$new"
            return 1
        fi
        [ "$alone" = "1" ] && [ "$n" -gt 0 ] && jq -e '. == {}' "$new" >/dev/null 2>&1 && drop_file=1
    fi

    if [ "$DRY_RUN" = "1" ]; then
        if [ "$drop_file" = "1" ]; then
            printf '%-50s - would remove (only held %s entries)%s\n' "$pretty" "$ORG" "$label"
        elif [ "$n" -gt 0 ]; then
            printf '%-50s - would remove %s %s entries (%s)%s\n' "$pretty" "$n" "$ORG" "$why" "$label"
        fi
        printf '%-50s - would remove sidecar %s%s\n' "$pretty" "$(pretty_path "$ours")" "$label"
        if [ "$alone" = "1" ] && [ "$keep_feed" = "0" ]; then
            retired_feed_sidecars "$stem" "$dir" | while IFS= read -r f; do
                printf '%-50s - would remove sidecar %s%s\n' "$pretty" "$(pretty_path "$f")" "$label"
            done
        fi
        rm -f "$new"
        return 0
    fi

    # The live file changes before the sidecar goes, so a failed write
    # leaves the baseline for the next run.
    if [ "$drop_file" = "1" ]; then
        if ! rotate_history "$stem" "$dir" || ! rm -f -- "$live"; then
            printf 'error: could not remove %s; sidecar kept, rerun install.\n' "$pretty" >&2
            rm -f "$new"
            return 1
        fi
        printf '%-50s - removed (only held %s entries)%s\n' "$pretty" "$ORG" "$label"
    elif [ "$n" -gt 0 ]; then
        if ! rotate_history "$stem" "$dir" || ! atomic_write "$live" "$new"; then
            printf 'error: could not write %s; sidecar kept, rerun install.\n' "$pretty" >&2
            rm -f "$new"
            return 1
        fi
        printf '%-50s - removed %s %s entries (%s)%s\n' "$pretty" "$n" "$ORG" "$why" "$label"
    fi
    rm -f "$new"

    rm -f -- "$ours" || return 1
    printf '%-50s - removed sidecar %s%s\n' "$pretty" "$(pretty_path "$ours")" "$label"
    if [ "$keep_feed" = "1" ]; then
        while IFS= read -r f; do
            printf '%-50s = kept %s (no %s.json: the only copy of your own entries)%s\n' \
                "$pretty" "$(pretty_path "$f")" "$stem" "$label"
        done < <(retired_feed_sidecars "$stem" "$dir")
    elif [ "$alone" = "1" ]; then
        while IFS= read -r f; do
            rm -f -- "$f" || return 1
            printf '%-50s - removed sidecar %s%s\n' "$pretty" "$(pretty_path "$f")" "$label"
        done < <(retired_feed_sidecars "$stem" "$dir")
    fi
}

# The user-managed and passthrough sidecars for <stem> present in <dir>: they
# only fed the render, so they go with ours once no other org's sidecar is left.
retired_feed_sidecars() {
    local f
    for f in "$(user_sidecar "$1" "$2")" "$(passthrough_path "$1" "$2")"; do
        if [ -e "$f" ] || [ -L "$f" ]; then printf '%s\n' "$f"; fi
    done
    return 0
}

status_retired() {
    local stem="$1" dir="$2" ours
    ours=$(org_sidecar "$stem" "$dir")
    [ -f "$ours" ] || return 0
    printf '%-50s ~ still holds %s entries; make install removes them%s\n' \
        "$(pretty_path "$(target_path "$stem" "$dir")")" "$ORG" "$(side_label "$dir")"
}

diff_retired() {
    local stem="$1" dir="$2" live ours pretty new n f alone=1
    live=$(target_path "$stem" "$dir")
    ours=$(org_sidecar "$stem" "$dir")
    pretty=$(pretty_path "$live")
    [ -f "$ours" ] || return 0
    retired_shared "$stem" "$dir" && alone=0
    if [ ! -f "$live" ]; then
        printf '%s ~ no file; %s sidecar to remove:%s\n' "$pretty" "$ORG" "$(side_label "$dir")"
        printf '  %s\n' "$(pretty_path "$ours")"
        return 0
    fi
    new=$(mktemp)
    if ! n=$(retired_strip "$stem" "$dir" "$new" "$alone"); then
        printf '%s ! cannot compute the %s cleanup (does it parse?); install will stop here%s\n' \
            "$pretty" "$ORG" "$(side_label "$dir")"
    elif [ "$n" -gt 0 ]; then
        printf '%s ~ differs (%s entries to remove):%s\n' "$pretty" "$ORG" "$(side_label "$dir")"
        diff -u "$live" "$new" || true
    else
        printf '%s ~ no %s entries left; sidecars to remove:%s\n' "$pretty" "$ORG" "$(side_label "$dir")"
        printf '  %s\n' "$(pretty_path "$ours")"
        if [ "$alone" = "1" ]; then
            retired_feed_sidecars "$stem" "$dir" | while IFS= read -r f; do printf '  %s\n' "$(pretty_path "$f")"; done
        fi
    fi
    rm -f "$new"
}

# ---------------------------------------------------------------------------
# Gemini Policy Engine (TOML) render path
# ---------------------------------------------------------------------------
# Separate, simpler pipeline from the JSON targets: no sidecars, no union, no
# user-edit promotion, no passthrough. Each installer owns one
# <org>-managed.toml; the Policy Engine combines every *.toml in the dir, so
# coexistence is free. Reuses the format-agnostic primitives (atomic_write,
# WSL detect/dual-pass, pretty_path, side_label, history rotation).

# Render the canonical managed .toml from the meta-source. Output is sorted +
# deduped (via jq `unique`) so re-renders are byte-identical and idempotent.
# shell.allow -> exact `commandRegex`, `decision = "allow"` (low priority);
# shell.deny -> `commandPrefix`, higher priority `decision = "deny"` so deny
# wins, mirroring the JSON harnesses. Values are emitted via jq `tojson`,
# which produces a properly escaped string literal compatible with TOML
# basic strings.
render_gemini_toml() {
    local meta="$1"
    printf '# Gemini CLI Policy Engine rules managed by the %s allowlists installer.\n' "$ORG"
    printf '# Generated from %s; edits here are overwritten on re-render.\n' "$(pretty_path "$ALLOWLISTS_SRC")"
    printf '# Regenerate with the agents Makefile: make install-allowlists\n'
    printf '# Other *.toml files in this directory are never read or modified.\n'
    jq -r "$ALLOWLIST_JQ"'
        (.shell.allow // []) | map(shell_norm) | unique | .[] |
        "\n[[rule]]\ntoolName = \"run_shell_command\"\ncommandRegex = " + (gemini_allow_regex | tojson) +
        "\ndecision = \"allow\"\npriority = 100"
    ' "$meta"
    jq -r "$ALLOWLIST_JQ"'
        (.shell.deny // []) | map(shell_norm) | unique | .[] |
        "\n[[rule]]\ntoolName = \"run_shell_command\"\ncommandPrefix = " + tojson +
        "\ndecision = \"deny\"\npriority = 900"
    ' "$meta"
}

# Rotate $dir/.history/<org>-managed.toml.N (N -> N+1, unbounded), mirroring
# rotate_history but for the .toml managed file.
rotate_gemini_history() {
    rotate_named_history "$1" "${ORG}-managed.toml"
}

# Rotate $dir/.history/<base>.N (N -> N+1, unbounded) and copy $dir/<base> to
# .1, for the TOML files (Gemini's <org>-managed.toml, grok's
# managed_config.toml).
rotate_named_history() {
    local dir="$1" base="$2"
    local live="$dir/$base"
    [ -f "$live" ] || return 0

    local hist
    hist=$(history_dir_of "$dir")
    mkdir -p "$hist"

    local max=0 entry n
    while IFS= read -r entry; do
        n="${entry##*.}"
        case "$n" in
            ''|*[!0-9]*) continue ;;
        esac
        [ "$n" -gt "$max" ] && max="$n"
    done < <(find "$hist" -maxdepth 1 -name "$base.[0-9]*" -type f 2>/dev/null)

    local i src dst
    i="$max"
    while [ "$i" -ge 1 ]; do
        src="$hist/$base.$i"
        dst="$hist/$base.$((i+1))"
        # A link at the destination would take the backup into its target.
        if [ -f "$src" ]; then
            if [ -L "$dst" ]; then rm -f -- "$dst"; fi
            mv -- "$src" "$dst"
        fi
        i=$((i - 1))
    done

    rm -f -- "$hist/$base.1"   # never write through a link at .1 (see rotate_history)
    cp -- "$live" "$hist/$base.1"
}

apply_gemini_target() {
    local dir="$1"
    local live pretty label
    live=$(gemini_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")

    local proposed
    proposed=$(mktemp)
    render_gemini_toml "$ALLOWLISTS_SRC" > "$proposed"

    if [ -f "$live" ] && cmp -s "$proposed" "$live"; then
        printf '%-50s = no change (idempotent)%s\n' "$pretty" "$label"
        rm -f "$proposed"
        return 0
    fi

    if [ "$DRY_RUN" = "1" ]; then
        if [ -f "$live" ]; then
            printf '%-50s ~ would re-render (%d bytes)%s\n' "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
        else
            printf '%-50s + would create (%d bytes)%s\n'    "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
        fi
        rm -f "$proposed"
        return 0
    fi

    [ -f "$live" ] && rotate_gemini_history "$dir"
    atomic_write "$live" "$proposed"
    rm -f "$proposed"
    printf '%-50s + wrote (%d bytes)%s\n' "$pretty" "$(wc -c < "$live" | tr -d ' ')" "$label"
}

# Uninstall: rotate the current managed file into .history/ then remove it.
# Nothing to re-render — other installers' *.toml files are independent.
remove_gemini_target() {
    local dir="$1"
    local live pretty label
    live=$(gemini_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")

    if [ ! -f "$live" ]; then
        printf '%-50s = nothing to remove%s\n' "$pretty" "$label"
        return 0
    fi

    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s - would remove managed policy%s\n' "$pretty" "$label"
        return 0
    fi

    rotate_gemini_history "$dir"
    rm -f -- "$live"
    rmdir "$(dirname "$live")" 2>/dev/null || true
    printf '%-50s - removed managed policy%s\n' "$pretty" "$label"
}

status_gemini_target() {
    local dir="$1"
    local live pretty label
    live=$(gemini_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")

    if [ ! -f "$live" ]; then
        printf '%-50s -- not installed%s\n' "$pretty" "$label"
        return 0
    fi

    local proposed bytes rules marker
    proposed=$(mktemp)
    render_gemini_toml "$ALLOWLISTS_SRC" > "$proposed"
    bytes=$(wc -c < "$live" | tr -d ' ')
    rules=$(awk '/^\[\[rule\]\]/ { c++ } END { print c + 0 }' "$live")
    if cmp -s "$proposed" "$live"; then
        marker="OK current"
    else
        marker="~ drift"
    fi
    printf '%-50s %s (%s bytes, %s rules)%s\n' "$pretty" "$marker" "$bytes" "$rules" "$label"
    rm -f "$proposed"
}

diff_gemini_target() {
    local dir="$1"
    local live pretty label
    live=$(gemini_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")

    local proposed
    proposed=$(mktemp)
    render_gemini_toml "$ALLOWLISTS_SRC" > "$proposed"

    if [ ! -f "$live" ]; then
        printf '%-50s + would create (%s bytes)%s\n' "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
        rm -f "$proposed"
        return 0
    fi
    if cmp -s "$proposed" "$live"; then
        printf '%-50s = match%s\n' "$pretty" "$label"
        rm -f "$proposed"
        return 0
    fi

    printf '%s ~ differs:%s\n' "$pretty" "$label"
    diff -u "$live" "$proposed" || true
    rm -f "$proposed"
}

restore_gemini_target() {
    local dir="$1" n="$2"
    local live pretty src label base
    live=$(gemini_file "$dir")
    pretty=$(pretty_path "$live")
    base="${ORG}-managed.toml"
    src=$(gemini_history_file "$dir" "$n")
    label=$(side_label "$dir")

    if [ ! -f "$src" ]; then
        printf '%-50s ! .history/%s.%s not found; skipping%s\n' \
            "$pretty" "$base" "$n" "$label"
        return 0
    fi

    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s ~ would restore from %s%s\n' "$pretty" "$(pretty_path "$src")" "$label"
        return 0
    fi

    # Snapshot before rotating (rotate shifts .N->.N+1, moving $src).
    local snap
    snap=$(mktemp)
    cp -- "$src" "$snap"

    [ -f "$live" ] && rotate_gemini_history "$dir"
    atomic_write "$live" "$snap"
    rm -f "$snap"
    printf '%-50s + restored from %s%s\n' "$pretty" "$(pretty_path "$src")" "$label"
}

# ---------------------------------------------------------------------------
# Grok Build TUI (`grok`): ~/.grok/managed_config.toml
# ---------------------------------------------------------------------------
# grok reads ~/.grok/managed_config.toml as the per-user managed layer, below
# the user's own config.toml, which this installer never touches. The managed
# file is ours outright (it starts with GROK_HEADER), rendered from every
# org's sidecar beside it (.managed_config.<org>-managed.json, {allow, deny}
# lists from grok_rules in allowlist.jq), so two installers share it. There is
# no user-edit promotion and no passthrough: the user's own rules belong in
# config.toml. A managed_config.toml without our header (written by hand, or
# pushed by an admin) is left untouched and reported as a conflict.
#
# The same file sets [compat.cursor] hooks = false: grok also scans Cursor's
# hooks.json, and the desktop deny hook there speaks Cursor's hook format,
# which grok answers by failing open. grok enforces the deny list itself.

GROK_STEM="managed_config"
GROK_HEADER="# Grok Build (grok) rules managed by the agents allowlists installer."

grok_dirs() {
    printf '%s\n' "$GROK_DATA_HOME"
    [ -n "$WIN_HOME" ] && printf '%s\n' "$WIN_GROK_DATA_HOME"
    return 0
}

grok_file() { printf '%s/%s.toml' "$1" "$GROK_STEM"; }

# True when $1 holds a managed_config.toml this installer didn't write.
grok_is_foreign() {
    local live
    live=$(grok_file "$1")
    [ -f "$live" ] || return 1
    [ "$(head -n 1 "$live")" != "$GROK_HEADER" ]
}

# Render the TOML from the {allow, deny} sidecars named in $2... (any order);
# $1 names the orgs they come from, comma-separated.
render_grok_toml() {
    local orgs="$1"; shift
    printf '%s\n' "$GROK_HEADER"
    printf '# Orgs: %s. Generated from the .%s.<org>-managed.json sidecars here;\n' "$orgs" "$GROK_STEM"
    printf '# edits are overwritten. Put your own settings in config.toml, which\n'
    printf '# grok reads after this file. Regenerate with: make install-allowlists\n'
    jq -r -s '
        def arr($name; $xs):
            if ($xs | length) == 0 then $name + " = []"
            else $name + " = [\n" + ($xs | map("  " + tojson + ",") | join("\n")) + "\n]"
            end;
        (map(.allow // []) | add // [] | unique) as $allow
        | (map(.deny // []) | add // [] | unique) as $deny
        | "\n[permission]\n" + arr("allow"; $allow) + "\n" + arr("deny"; $deny) + "\n"
          + "\n[compat.cursor]\n"
          + "# Turns off every Cursor-format hooks.json in grok, user and project\n"
          + "# alike: the desktop deny hook in ~/.cursor/hooks.json fails open under\n"
          + "# grok, which enforces the deny list above itself. Hooks meant for grok\n"
          + "# go in ~/.grok/hooks/ or a repo .grok/hooks/ dir.\n"
          + "hooks = false"
    ' "$@"
}

# Sidecars for $dir that feed the render, one "<org>|<path>" per line: every
# org's on disk, with ours swapped for $2 when given (install, dry-run) or
# left out when $2 is "-" (uninstall).
grok_inputs() {
    local dir="$1" ours="${2:-}" f org
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        org=$(basename "$f")
        org=${org#".$GROK_STEM."}
        org=${org%-managed.json}
        [ -n "$ours" ] && [ "$org" = "$ORG" ] && continue
        printf '%s|%s\n' "$org" "$f"
    done < <(list_org_sidecars "$GROK_STEM" "$dir")
    if [ -n "$ours" ] && [ "$ours" != "-" ]; then printf '%s|%s\n' "$ORG" "$ours"; fi
    return 0
}

# Writes the proposed managed_config.toml for $1 to $3; $2 as in grok_inputs.
# Returns 3 when no sidecar is left (nothing to render), and 1 when the
# render itself fails, so a caller never mistakes a failure for "remove it".
grok_propose() {
    local dir="$1" ours="$2" out="$3" files=() line orgs
    while IFS= read -r line; do files+=("${line#*|}"); done < <(grok_inputs "$dir" "$ours")
    [ "${#files[@]}" -gt 0 ] || return 3
    orgs=$(grok_inputs "$dir" "$ours" | cut -d'|' -f1 | LC_ALL=C sort -u | paste -s -d, - | sed 's/,/, /g')
    render_grok_toml "$orgs" "${files[@]}" > "$out" || return 1
}

apply_grok_target() {
    local dir="$1"
    local live pretty label sidecar
    live=$(grok_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")
    sidecar=$(org_sidecar "$GROK_STEM" "$dir")

    if grok_is_foreign "$dir"; then
        CONFLICTS+=("$pretty was not written by this installer; grok rules not installed there$label")
        return 0
    fi

    local ours proposed
    ours=$(mktemp)
    proposed=$(mktemp)
    if ! jq -S "$ALLOWLIST_JQ"'grok_rules' "$ALLOWLISTS_SRC" > "$ours" \
        || ! grok_propose "$dir" "$ours" "$proposed"; then
        printf 'error: rendering %s failed; left untouched.\n' "$pretty" >&2
        rm -f "$ours" "$proposed"
        return 1
    fi

    if [ -f "$live" ] && cmp -s "$proposed" "$live"; then
        [ "$DRY_RUN" = "1" ] || write_org_sidecar "$sidecar" "$ours" || {
            printf 'error: could not update sidecar %s; rerun install.\n' "$(pretty_path "$sidecar")" >&2
            rm -f "$ours" "$proposed"; return 1; }
        printf '%-50s = no change (idempotent)%s\n' "$pretty" "$label"
        rm -f "$ours" "$proposed"
        return 0
    fi

    if [ "$DRY_RUN" = "1" ]; then
        if [ -f "$live" ]; then
            printf '%-50s ~ would re-render (%d bytes)%s\n' "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
        else
            printf '%-50s + would create (%d bytes)%s\n'    "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
        fi
        rm -f "$ours" "$proposed"
        return 0
    fi

    # The live file first, then the sidecar that records it (as for the JSON
    # targets), so a failed write leaves the old baseline.
    if ! rotate_named_history "$dir" "$GROK_STEM.toml" || ! atomic_write "$live" "$proposed"; then
        printf 'error: could not write %s; sidecar not updated.\n' "$pretty" >&2
        rm -f "$ours" "$proposed"
        return 1
    fi
    if ! write_org_sidecar "$sidecar" "$ours"; then
        printf 'error: wrote %s but not its sidecar %s; rerun install.\n' "$pretty" "$(pretty_path "$sidecar")" >&2
        rm -f "$ours" "$proposed"
        return 1
    fi
    printf '%-50s + wrote (%d bytes)%s\n' "$pretty" "$(wc -c < "$live" | tr -d ' ')" "$label"
    rm -f "$ours" "$proposed"
}

# Uninstall: drop our sidecar and re-render from the others; with none left
# the file goes (its backup stays in .history/).
remove_grok_target() {
    local dir="$1"
    local live pretty label sidecar proposed
    live=$(grok_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")
    sidecar=$(org_sidecar "$GROK_STEM" "$dir")

    if [ ! -f "$sidecar" ]; then
        printf '%-50s = nothing to remove%s\n' "$pretty" "$label"
        return 0
    fi
    if grok_is_foreign "$dir"; then
        CONFLICTS+=("$pretty was replaced by a file this installer didn't write; left it, removed only $(pretty_path "$sidecar")$label")
        [ "$DRY_RUN" = "1" ] || rm -f -- "$sidecar"
        return 0
    fi

    proposed=$(mktemp)
    local rc=0
    grok_propose "$dir" "-" "$proposed" || rc=$?
    if [ "$rc" = "1" ]; then
        printf 'error: rendering %s without %s failed; left untouched.\n' "$pretty" "$ORG" >&2
        rm -f "$proposed"
        return 1
    elif [ "$rc" = "0" ]; then
        if [ "$DRY_RUN" = "1" ]; then
            printf '%-50s ~ would re-render without %s%s\n' "$pretty" "$ORG" "$label"
        else
            rotate_named_history "$dir" "$GROK_STEM.toml" && atomic_write "$live" "$proposed" && rm -f -- "$sidecar" \
                || { printf 'error: could not re-render %s\n' "$pretty" >&2; rm -f "$proposed"; return 1; }
            printf '%-50s ~ re-rendered without %s%s\n' "$pretty" "$ORG" "$label"
        fi
    elif [ "$DRY_RUN" = "1" ]; then
        printf '%-50s - would remove managed config%s\n' "$pretty" "$label"
    else
        rotate_named_history "$dir" "$GROK_STEM.toml" && rm -f -- "$live" "$sidecar" \
            || { printf 'error: could not remove %s\n' "$pretty" >&2; rm -f "$proposed"; return 1; }
        rmdir "$dir" 2>/dev/null || true
        printf '%-50s - removed managed config%s\n' "$pretty" "$label"
    fi
    rm -f "$proposed"
}

status_grok_target() {
    local dir="$1"
    local live pretty label proposed ours marker rules
    live=$(grok_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")
    if [ ! -f "$live" ]; then
        printf '%-50s -- not installed%s\n' "$pretty" "$label"
        return 0
    fi
    if grok_is_foreign "$dir"; then
        printf '%-50s ! not written by this installer%s\n' "$pretty" "$label"
        return 0
    fi
    ours=$(mktemp); proposed=$(mktemp)
    jq -S "$ALLOWLIST_JQ"'grok_rules' "$ALLOWLISTS_SRC" > "$ours" 2>/dev/null || true
    if grok_propose "$dir" "$ours" "$proposed" && cmp -s "$proposed" "$live"; then
        marker="OK current"
    else
        marker="~ drift"
    fi
    rules=$(grep -c '^  "' "$live" || true)
    printf '%-50s %s (%s bytes, %s rules)%s\n' "$pretty" "$marker" "$(wc -c < "$live" | tr -d ' ')" "$rules" "$label"
    rm -f "$ours" "$proposed"
}

diff_grok_target() {
    local dir="$1"
    local live pretty label proposed ours
    live=$(grok_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")
    if grok_is_foreign "$dir"; then
        printf '%-50s ! not written by this installer; install leaves it%s\n' "$pretty" "$label"
        return 0
    fi
    ours=$(mktemp); proposed=$(mktemp)
    jq -S "$ALLOWLIST_JQ"'grok_rules' "$ALLOWLISTS_SRC" > "$ours"
    grok_propose "$dir" "$ours" "$proposed"
    if [ ! -f "$live" ]; then
        printf '%-50s + would create (%s bytes)%s\n' "$pretty" "$(wc -c < "$proposed" | tr -d ' ')" "$label"
    elif cmp -s "$proposed" "$live"; then
        printf '%-50s = match%s\n' "$pretty" "$label"
    else
        printf '%s ~ differs:%s\n' "$pretty" "$label"
        diff -u "$live" "$proposed" || true
    fi
    rm -f "$ours" "$proposed"
}

restore_grok_target() {
    local dir="$1" n="$2"
    local live pretty label src snap
    live=$(grok_file "$dir")
    pretty=$(pretty_path "$live")
    label=$(side_label "$dir")
    src="$(history_dir_of "$dir")/$GROK_STEM.toml.$n"
    if grok_is_foreign "$dir"; then
        CONFLICTS+=("$pretty was not written by this installer; not restored over$label")
        return 0
    fi
    if [ ! -f "$src" ]; then
        printf '%-50s ! .history/%s.toml.%s not found; skipping%s\n' "$pretty" "$GROK_STEM" "$n" "$label"
        return 0
    fi
    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s ~ would restore from %s%s\n' "$pretty" "$(pretty_path "$src")" "$label"
        return 0
    fi
    snap=$(mktemp)
    cp -- "$src" "$snap"
    rotate_named_history "$dir" "$GROK_STEM.toml"
    atomic_write "$live" "$snap"
    rm -f "$snap"
    printf '%-50s + restored from %s%s\n' "$pretty" "$(pretty_path "$src")" "$label"
}

# Every grok sidecar must parse as one object of string lists, or nothing is
# written (the same rule validate_inputs applies to the JSON targets).
validate_grok_inputs() {
    local dir f bad=0
    while IFS= read -r dir; do
        while IFS= read -r f; do
            [ -n "$f" ] || continue
            if ! jq -s -e 'length == 1 and (.[0] | type) == "object"
                    and all(.[0][]; type == "array" and all(.[]; type == "string"))' "$f" >/dev/null 2>&1; then
                printf 'error: %s is not a grok rules sidecar ({"allow":[...],"deny":[...]}); nothing was written.\n' \
                    "$(pretty_path "$f")" >&2
                bad=1
            fi
        done < <(list_org_sidecars "$GROK_STEM" "$dir")
    done < <(grok_dirs)
    if [ "$bad" = "1" ]; then
        ABORTED=1
        return 1
    fi
}

# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

print_header() {
    local verb="$1"
    printf '%s: org=%s, source=%s\n' \
        "$verb" "$ORG" "$(pretty_path "$ALLOWLISTS_SRC")"
    if [ -n "$WIN_HOME" ]; then
        printf '       windows host home detected at %s (dual pass)\n' \
            "$(pretty_path "$WIN_HOME")"
    fi
}

print_notes() {
    [ "${#NOTES[@]}" -gt 0 ] || return 0
    printf '\nnotes:\n'
    local n
    for n in "${NOTES[@]}"; do
        printf '  ! %s\n' "$n"
    done
}

print_conflicts() {
    [ "${#CONFLICTS[@]}" -gt 0 ] || return 0
    printf '\nconflicts (left untouched):\n'
    local c
    for c in "${CONFLICTS[@]}"; do
        printf '  ! %s\n' "$c"
    done
}

# Walk each target and gather foreign-history notes. Computed once per
# directory (since multiple targets share .history/).
collect_foreign_notes() {
    local seen=""
    local stem dir kind
    while IFS='|' read -r stem dir kind; do
        case "$seen" in
            *"|$dir|"*) continue ;;
        esac
        seen="$seen|$dir|"
        note_foreign_history_files "$dir"
    done < <(all_targets)
    # The retired targets' dirs hold the cleanup's backups.
    while IFS= read -r dir; do
        case "$seen" in
            *"|$dir|"*) continue ;;
        esac
        seen="$seen|$dir|"
        note_foreign_history_files "$dir"
    done < <(retired_dirs)
}

# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

cmd_install() {
    DRY_RUN=0
    init_win_home
    init_win_dests
    acquire_lock
    print_header "install-allowlists"
    local stem dir kind gdir why
    validate_inputs || exit 1
    validate_grok_inputs || exit 1
    validate_meta || exit 1
    while IFS='|' read -r stem dir kind; do
        apply_one_target "$stem" "$dir" "$kind" || ABORTED=1
        [ "$ABORTED" = "1" ] && break
    done < <(all_targets)
    if [ "$ABORTED" != "1" ]; then
        while IFS='|' read -r stem dir why; do
            clear_retired "$stem" "$dir" "$why" || ABORTED=1
            [ "$ABORTED" = "1" ] && break
        done < <(retired_targets)
    fi
    if [ "$ABORTED" != "1" ]; then
        while IFS= read -r gdir; do
            apply_gemini_target "$gdir"
        done < <(gemini_dirs)
        while IFS= read -r gdir; do
            apply_grok_target "$gdir" || ABORTED=1
        done < <(grok_dirs)
    fi
    collect_foreign_notes
    print_notes
    print_conflicts
    if [ "$ABORTED" = "1" ]; then exit 1; fi
}

cmd_uninstall() {
    DRY_RUN=0
    init_win_home
    init_win_dests
    acquire_lock
    print_header "uninstall-allowlists"
    local stem dir kind gdir why
    validate_inputs || exit 1
    validate_grok_inputs || exit 1
    while IFS='|' read -r stem dir kind; do
        remove_one_target "$stem" "$dir" "$kind"
    done < <(all_targets)
    while IFS='|' read -r stem dir why; do
        clear_retired "$stem" "$dir" "$why" || ABORTED=1
    done < <(retired_targets)
    while IFS= read -r gdir; do
        remove_gemini_target "$gdir"
    done < <(gemini_dirs)
    while IFS= read -r gdir; do
        remove_grok_target "$gdir" || ABORTED=1
    done < <(grok_dirs)
    if [ "$ABORTED" = "1" ]; then exit 1; fi
    maybe_remove_history_on_uninstall
    print_notes
    print_conflicts
}

cmd_dry_run() {
    DRY_RUN=1
    init_win_home
    init_win_dests
    acquire_lock
    print_header "dry-run-allowlists"
    local stem dir kind gdir why
    validate_inputs || exit 1
    validate_grok_inputs || exit 1
    validate_meta || exit 1
    while IFS='|' read -r stem dir kind; do
        apply_one_target "$stem" "$dir" "$kind" || ABORTED=1
        [ "$ABORTED" = "1" ] && break
    done < <(all_targets)
    if [ "$ABORTED" != "1" ]; then
        while IFS='|' read -r stem dir why; do
            clear_retired "$stem" "$dir" "$why" || ABORTED=1
            [ "$ABORTED" = "1" ] && break
        done < <(retired_targets)
    fi
    if [ "$ABORTED" != "1" ]; then
        while IFS= read -r gdir; do
            apply_gemini_target "$gdir"
        done < <(gemini_dirs)
        while IFS= read -r gdir; do
            apply_grok_target "$gdir" || ABORTED=1
        done < <(grok_dirs)
    fi
    collect_foreign_notes
    print_notes
    print_conflicts
    if [ "$ABORTED" = "1" ]; then exit 1; fi
}

cmd_status() {
    DRY_RUN=1
    init_win_home
    init_win_dests
    print_header "status-allowlists"
    local stem dir kind gdir why
    while IFS='|' read -r stem dir kind; do
        status_one_target "$stem" "$dir" "$kind"
    done < <(all_targets)
    while IFS='|' read -r stem dir why; do
        status_retired "$stem" "$dir"
    done < <(retired_targets)
    while IFS= read -r gdir; do
        status_gemini_target "$gdir"
    done < <(gemini_dirs)
    while IFS= read -r gdir; do
        status_grok_target "$gdir"
    done < <(grok_dirs)
    collect_foreign_notes
    print_notes
    print_conflicts
}

cmd_diff() {
    DRY_RUN=1
    init_win_home
    init_win_dests
    print_header "diff-allowlists"
    local stem dir kind gdir why
    while IFS='|' read -r stem dir kind; do
        diff_one_target "$stem" "$dir" "$kind"
    done < <(all_targets)
    while IFS='|' read -r stem dir why; do
        diff_retired "$stem" "$dir"
    done < <(retired_targets)
    while IFS= read -r gdir; do
        diff_gemini_target "$gdir"
    done < <(gemini_dirs)
    while IFS= read -r gdir; do
        diff_grok_target "$gdir"
    done < <(grok_dirs)
}

cmd_restore() {
    if [ -z "$RESTORE_N" ]; then
        printf 'error: RESTORE_N must be set (e.g. `make restore-allowlists N=2`)\n' >&2
        exit 2
    fi
    case "$RESTORE_N" in
        ''|*[!0-9]*) printf 'error: RESTORE_N must be a positive integer\n' >&2; exit 2 ;;
    esac
    [ "$RESTORE_N" -ge 1 ] || { printf 'error: RESTORE_N must be >= 1\n' >&2; exit 2; }

    DRY_RUN=0
    init_win_home
    init_win_dests
    acquire_lock
    print_header "restore-allowlists"

    local restrict_stem="" do_json=1 do_gemini=1 do_grok=1
    if [ -n "$RESTORE_FILE" ]; then
        case "$RESTORE_FILE" in
            permissions.json)
                restrict_stem="${RESTORE_FILE%.json}"
                do_gemini=0; do_grok=0
                ;;
            "${ORG}-managed.toml")
                do_json=0; do_grok=0
                ;;
            "$GROK_STEM.toml")
                do_json=0; do_gemini=0
                ;;
            *)
                printf 'error: RESTORE_FILE must be one of permissions.json, %s-managed.toml, %s.toml\n' "$ORG" "$GROK_STEM" >&2
                exit 2
                ;;
        esac
    fi

    local stem dir kind gdir
    if [ "$do_json" = "1" ]; then
        while IFS='|' read -r stem dir kind; do
            if [ -n "$restrict_stem" ] && [ "$stem" != "$restrict_stem" ]; then
                continue
            fi
            restore_one_target "$stem" "$dir" "$kind" "$RESTORE_N"
        done < <(all_targets)
    fi
    if [ "$do_gemini" = "1" ]; then
        while IFS= read -r gdir; do
            restore_gemini_target "$gdir" "$RESTORE_N"
        done < <(gemini_dirs)
    fi
    if [ "$do_grok" = "1" ]; then
        while IFS= read -r gdir; do
            restore_grok_target "$gdir" "$RESTORE_N"
        done < <(grok_dirs)
    fi
    print_conflicts
}

cmd_clean() {
    DRY_RUN=0
    init_win_home
    init_win_dests
    acquire_lock
    print_header "clean-allowlists"
    local seen="" stem dir kind gdir
    while IFS='|' read -r stem dir kind; do
        case "$seen" in
            *"|$dir|"*) continue ;;
        esac
        seen="$seen|$dir|"
        clean_one_dir "$dir"
    done < <(all_targets)
    while IFS= read -r gdir; do
        case "$seen" in
            *"|$gdir|"*) continue ;;
        esac
        seen="$seen|$gdir|"
        clean_one_dir "$gdir"
    done < <(gemini_dirs; grok_dirs; retired_dirs)
}

# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

usage() {
    cat <<EOF
usage: $0 {install|uninstall|dry-run|status|diff|restore|clean}

This script is invoked by the agents Makefile with the appropriate environment.
Run \`make help\` from the Makefile directory for user-facing entry points.

Required env: ORG, ALLOWLISTS_SRC
Optional env: CURSOR_DATA_HOME, CLAUDE_CONFIG_DIRS, GEMINI_DATA_HOME, GROK_DATA_HOME,
              MAKEFILE_LABEL
              WIN_HOME (auto-detected under WSL; set to "" to disable dual pass)
              WIN_CURSOR_DATA_HOME, WIN_CLAUDE_DATA_HOME, WIN_GEMINI_DATA_HOME,
              WIN_GROK_DATA_HOME (derived from WIN_HOME)
              RESTORE_N (for restore), RESTORE_FILE (for restore, optional:
              permissions.json | <org>-managed.toml | managed_config.toml)
              REMOVE_HISTORY (for uninstall: yes/no to skip the prompt)
EOF
}

case "${1:-}" in
    install)    MODE=install;    cmd_install ;;
    uninstall)  MODE=uninstall;  cmd_uninstall ;;
    dry-run)    MODE=dry-run;    cmd_dry_run ;;
    status)     MODE=status;     cmd_status ;;
    diff)       MODE=diff;       cmd_diff ;;
    restore)    MODE=restore;    cmd_restore ;;
    clean)      MODE=clean;      cmd_clean ;;
    -h|--help|help|"") usage; exit 0 ;;
    *) usage; exit 2 ;;
esac
