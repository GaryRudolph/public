#!/usr/bin/env bash
# Block-marker installer for AGENTS.md-style global agent configuration.
#
# Manages a single $ORG-keyed block in each home configuration file, leaving
# all other content byte-for-byte intact. Also cleans up legacy v1 per-project
# artifacts (Cursor / JetBrains symlinks and matching .gitignore entries).
#
# Each tool's block follows its mode. A tool in plugin mode gets the core from
# the $ORG plugin, so install strips the block this installer wrote
# before. Uninstall removes every block whatever the modes.
#
# Required env (set by the calling Makefile):
#   ORG               installer identity ("agerpoint", "personal", ...)
#   SOURCE_AGENTS     absolute path to the canonical AGENTS.md
#   MAKEFILE_LABEL    human-readable label for the "managed by" line
#
# Home-file locations (Makefile passes its preferred defaults):
#   CLAUDE_CONFIG_DIRS (colon-separated absolute paths; each gets its own CLAUDE.md),
#   GEMINI_HOME, CODEX_HOME
#   CURSOR_GLOBAL_FILE           (Grok Build Desktop, formerly Cursor)
#   GROK_GLOBAL_FILE             (Grok Build CLI, `grok`: its global rules)
#   XCODE_CLAUDE_DIR, XCODE_CODEX_DIR
#
# Block modes (keep | remove; the Makefile derives them from the tool modes):
#   CLAUDE_BLOCK, GEMINI_BLOCK, CODEX_BLOCK, CURSOR_BLOCK, GROK_BLOCK
#
# Cursor extras:
#   CURSOR_EXTRA_SOURCES         colon list of .mdc rules whose bodies are
#                                appended to the Cursor block. They reach
#                                Cursor from the plugin in plugin mode; in
#                                home mode the block has to carry them.
#
# Sibling-repo scan (legacy cleanup only):
#   PROJECTS_DIR                 sibling-repo scan root
#   LEGACY_GITIGNORE_CURSOR      gitignore line to remove (cursor)
#   LEGACY_GITIGNORE_JETBRAINS   gitignore line to remove (jetbrains, optional)
#   LEGACY_CURSOR_GLOB           filename glob for cursor symlinks
#   LEGACY_JETBRAINS_GLOB        filename glob for jetbrains symlinks (optional)
#
# WSL -> Windows-host dual install:
#   WIN_HOME                     If set or auto-detected when /proc/version
#                                contains "microsoft", a second install pass
#                                runs against this path using FULLY INLINED
#                                content (not @-imports) in every home file.
#
# Subcommands:
#   install      Legacy cleanup, then write/update or strip the ORG block in
#                each home file according to its mode.
#   uninstall    Legacy cleanup, remove the ORG block from each home file.
#   dry-run      Show what install would do; no disk writes.
#   status       Report block presence, modes, and v1 artifacts.

set -euo pipefail

# ---------------------------------------------------------------------------
# Globals
# ---------------------------------------------------------------------------

: "${ORG:?ORG must be set}"
: "${SOURCE_AGENTS:?SOURCE_AGENTS must be set}"
: "${MAKEFILE_LABEL:=${SOURCE_AGENTS%/*}/Makefile}"

: "${CLAUDE_CONFIG_DIRS:=$HOME/.claude}"
: "${GEMINI_HOME:=$HOME/.gemini}"
: "${CODEX_HOME:=$HOME/.codex}"
: "${CURSOR_GLOBAL_FILE:=$HOME/AGENTS.md}"
: "${GROK_GLOBAL_FILE:=$HOME/.grok/AGENTS.md}"
: "${XCODE_CLAUDE_DIR:=$HOME/Library/Developer/Xcode/CodingAssistant/ClaudeAgentConfig}"
: "${XCODE_CODEX_DIR:=$HOME/Library/Developer/Xcode/CodingAssistant/codex}"

: "${PROJECTS_DIR:=}"
: "${LEGACY_GITIGNORE_CURSOR:=}"
: "${LEGACY_GITIGNORE_JETBRAINS:=}"
: "${LEGACY_CURSOR_GLOB:=}"
: "${LEGACY_JETBRAINS_GLOB:=}"

: "${CLAUDE_BLOCK:=keep}"
: "${GEMINI_BLOCK:=keep}"
: "${CODEX_BLOCK:=keep}"
: "${CURSOR_BLOCK:=keep}"
: "${GROK_BLOCK:=keep}"
: "${CURSOR_EXTRA_SOURCES:=}"

for block_var in CLAUDE_BLOCK GEMINI_BLOCK CODEX_BLOCK CURSOR_BLOCK GROK_BLOCK; do
    case "${!block_var}" in
        keep|remove) ;;
        *) printf '%s must be keep or remove (got %s)\n' "$block_var" "${!block_var}" >&2; exit 2 ;;
    esac
done

: "${WIN_HOME:=}"

# Set by subcommand dispatch; functions check this before writing.
MODE="install"            # install | uninstall | dry-run | status
DRY_RUN=0

# Accumulators printed at the end of every run.
CONFLICTS=()              # one message per committed v1 file detected

# ---------------------------------------------------------------------------
# Detection: WSL + Windows-host home
# ---------------------------------------------------------------------------

is_wsl() {
    [ -r /proc/version ] && grep -qi microsoft /proc/version 2>/dev/null
}

detect_win_home() {
    # Only attempt detection when running under WSL.
    is_wsl || return 1

    # cmd.exe interop must be available.
    command -v cmd.exe >/dev/null 2>&1 || return 1
    command -v wslpath >/dev/null 2>&1 || return 1

    local userprofile wsl_path
    userprofile=$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r' || true)
    [ -n "$userprofile" ] || return 1

    wsl_path=$(wslpath "$userprofile" 2>/dev/null || true)
    [ -n "$wsl_path" ] && [ -d "$wsl_path" ] || return 1

    printf '%s' "$wsl_path"
}

# Populate WIN_HOME if WSL is detected and the caller did not override it.
init_win_home() {
    if [ -n "$WIN_HOME" ]; then
        return
    fi
    if is_wsl; then
        local detected
        if detected=$(detect_win_home 2>/dev/null); then
            WIN_HOME="$detected"
        else
            printf 'note: WSL detected but Windows host home could not be resolved\n' >&2
            printf '      (cmd.exe interop or wslpath unavailable; Windows-native\n' >&2
            printf '      tools will not see the standards until this is fixed)\n' >&2
        fi
    fi
}

# ---------------------------------------------------------------------------
# Markers and pretty path
# ---------------------------------------------------------------------------

open_marker() { printf '# >>> %s >>>\n' "$ORG"; }
close_marker() { printf '# <<< %s <<<\n' "$ORG"; }
managed_line() { printf '# managed by %s -- do not edit by hand\n' "$MAKEFILE_LABEL"; }

# Shorten an absolute path for display: $HOME -> ~, otherwise as-is.
pretty_path() {
    local p="$1"
    case "$p" in
        "$HOME"/*) printf '~/%s' "${p#"$HOME"/}" ;;
        *)         printf '%s' "$p" ;;
    esac
}

# ---------------------------------------------------------------------------
# Block helpers
# ---------------------------------------------------------------------------

# Build the new block (markers + managed line + content) into a temp file.
# Args: $1 = output temp file, $2 = file containing block content (between markers)
build_block_file() {
    local out="$1"
    local content_file="$2"
    {
        open_marker
        managed_line
        cat "$content_file"
        close_marker
    } > "$out"
}

# Extract the current block (everything between OPEN and CLOSE, exclusive of
# the markers themselves) from a file. Writes to stdout. Prints nothing when
# the block is absent.
extract_block_body() {
    local file="$1"
    [ -f "$file" ] || return 0
    awk -v open_m="$(open_marker | tr -d '\n')" -v close_m="$(close_marker | tr -d '\n')" '
        $0 == open_m { in_block=1; next }
        $0 == close_m && in_block { in_block=0; next }
        in_block { print }
    ' "$file"
}

# Extract the WHOLE block including markers; produces the same bytes that
# build_block_file would write, suitable for byte-exact "no change" diffing.
extract_full_block() {
    local file="$1"
    [ -f "$file" ] || return 0
    awk -v open_m="$(open_marker | tr -d '\n')" -v close_m="$(close_marker | tr -d '\n')" '
        $0 == open_m { in_block=1 }
        in_block { print }
        $0 == close_m && in_block { in_block=0 }
    ' "$file"
}

# True if FILE contains a well-formed block for this $ORG (both markers present).
has_block() {
    local file="$1"
    [ -f "$file" ] || return 1
    grep -qxF "$(open_marker | tr -d '\n')" "$file" && \
        grep -qxF "$(close_marker | tr -d '\n')" "$file"
}

# Render the would-be block for the given content_file and compare against
# the current block in $file. Exit codes:
#   0  exact match (no change needed)
#   1  block missing (need to add)
#   2  block differs (need to replace)
block_state() {
    local file="$1"
    local content_file="$2"
    local would_be cur
    would_be=$(mktemp); build_block_file "$would_be" "$content_file"
    if ! has_block "$file"; then
        rm -f "$would_be"
        return 1
    fi
    cur=$(mktemp)
    extract_full_block "$file" > "$cur"
    if cmp -s "$would_be" "$cur"; then
        rm -f "$would_be" "$cur"
        return 0
    fi
    rm -f "$would_be" "$cur"
    return 2
}

# Pretty content stats: "<lines> line[s], <bytes> bytes"
content_stats() {
    local file="$1"
    local lines bytes
    lines=$(wc -l < "$file" 2>/dev/null | tr -d ' ')
    bytes=$(wc -c < "$file" 2>/dev/null | tr -d ' ')
    if [ "$lines" = "1" ]; then
        printf '%s line, %s bytes' "$lines" "$bytes"
    else
        printf '%s lines, %s bytes' "$lines" "$bytes"
    fi
}

# Render block body when this home file uses @-imports (Claude/Gemini on
# the native-side pass). Use a ~/ path when possible — `@~/...` is portable
# across engineer machines and is honored by Claude and Gemini. Cursor's
# AGENTS.md is plain markdown and does not expand @-imports.
render_import_content() {
    local out="$1"
    printf '@%s\n' "$(pretty_path "$SOURCE_AGENTS")" > "$out"
}

# Render block body when this home file inlines content (Codex and Cursor
# everywhere, AND every home file on the Windows-host pass).
render_inline_content() {
    local out="$1"
    cat "$SOURCE_AGENTS" > "$out"
}

# Render the Cursor block: the inlined core plus the bodies of the
# Cursor-only rules (frontmatter stripped), which left the core so Claude,
# Codex, and Gemini don't carry them.
render_cursor_content() {
    local out="$1" rule item
    cat "$SOURCE_AGENTS" > "$out"
    local IFS=':'
    for rule in $CURSOR_EXTRA_SOURCES; do
        [ -f "$rule" ] || continue
        printf '\n' >> "$out"
        awk 'NR == 1 && $0 == "---" { fm = 1; next } fm && $0 == "---" { fm = 0; next } !fm' "$rule" >> "$out"
    done
}

# Write the block, or strip one left from before when the tool has moved to
# its plugin. Args: $1 = keep | remove, then apply_block's arguments.
keep_or_remove() {
    local block_mode="$1"
    shift
    if [ "$block_mode" = "remove" ]; then
        remove_block_from "$1"
    else
        apply_block "$@"
    fi
}

# One Claude config dir per line, from the colon-separated list. Read as text,
# so a space or glob character in a path is kept literally.
claude_dirs() { printf '%s\n' "$CLAUDE_CONFIG_DIRS" | tr ':' '\n' | sed '/^$/d'; }

# Block mode for a home file, for status output.
block_mode_for() {
    local claude_dir
    while IFS= read -r claude_dir; do
        if [ "$1" = "$claude_dir/CLAUDE.md" ]; then printf '%s' "$CLAUDE_BLOCK"; return; fi
    done < <(claude_dirs)
    case "$1" in
        */.claude/CLAUDE.md)                          printf '%s' "$CLAUDE_BLOCK" ;;
        "$CODEX_HOME/AGENTS.md"|*/.codex/AGENTS.md)   printf '%s' "$CODEX_BLOCK" ;;
        "$GEMINI_HOME/GEMINI.md"|*/.gemini/GEMINI.md) printf '%s' "$GEMINI_BLOCK" ;;
        "$GROK_GLOBAL_FILE"|*/.grok/AGENTS.md)        printf '%s' "$GROK_BLOCK" ;;
        "$CURSOR_GLOBAL_FILE"|*/AGENTS.md)            printf '%s' "$CURSOR_BLOCK" ;;
        *) printf 'keep' ;;
    esac
}

# Atomic write of a string-content-from-file to the target file.
# Used by both install (replace/append) and uninstall (rewrite without block).
atomic_write() {
    local target="$1"
    local source="$2"
    local tmp="${target}.tmp.$$"
    mkdir -p "$(dirname "$target")"
    cp "$source" "$tmp"
    mv "$tmp" "$target"
}

# ---------------------------------------------------------------------------
# Per-file install / uninstall / dry-run actions
# ---------------------------------------------------------------------------

# Apply (install or dry-run) the block to a single file.
# Args: $1 = target file, $2 = content_file, [$3 = source label override]
apply_block() {
    local target="$1"
    local content_file="$2"
    local source_label="${3:-}"

    local pretty
    pretty=$(pretty_path "$target")

    local action state stats
    state=0
    block_state "$target" "$content_file" || state=$?

    stats=$(content_stats "$content_file")
    if [ -n "$source_label" ]; then
        stats="$(wc -c < "$content_file" | tr -d ' ') bytes inlined from $source_label"
    fi

    case "$state" in
        0)
            printf '%-50s = no change (block already current)\n' "$pretty"
            return
            ;;
        1)
            action="added"
            ;;
        2)
            action="replaced"
            ;;
    esac

    if [ "$DRY_RUN" = "1" ]; then
        case "$action" in
            added)    printf '%-50s + would add %s block (%s)\n'      "$pretty" "$ORG" "$stats" ;;
            replaced) printf '%-50s ~ would replace %s block (%s)\n'  "$pretty" "$ORG" "$stats" ;;
        esac
        return
    fi

    # Perform the write.
    mkdir -p "$(dirname "$target")"
    local new_full="${target}.new.$$"
    if [ ! -f "$target" ] || [ "$state" = "1" ]; then
        # Append-at-EOF path (covers both "no file" and "no block")
        if [ -f "$target" ]; then
            cat "$target" > "$new_full"
            # Ensure trailing newline before the block.
            if [ -s "$new_full" ] && [ -n "$(tail -c 1 "$new_full")" ]; then
                printf '\n' >> "$new_full"
            fi
        else
            : > "$new_full"
        fi
        {
            open_marker
            managed_line
            cat "$content_file"
            close_marker
        } >> "$new_full"
    else
        # In-place replace via awk.
        local block_tmp
        block_tmp=$(mktemp)
        {
            open_marker
            managed_line
            cat "$content_file"
            close_marker
        } > "$block_tmp"
        awk -v open_m="$(open_marker | tr -d '\n')" \
            -v close_m="$(close_marker | tr -d '\n')" \
            -v block_tmp="$block_tmp" '
            $0 == open_m {
                while ((getline line < block_tmp) > 0) print line
                close(block_tmp)
                in_block=1
                next
            }
            $0 == close_m && in_block { in_block=0; next }
            in_block { next }
            { print }
        ' "$target" > "$new_full"
        rm -f "$block_tmp"
    fi
    atomic_write "$target" "$new_full"
    rm -f "$new_full"

    case "$action" in
        added)    printf '%-50s + added %s block (%s)\n'    "$pretty" "$ORG" "$stats" ;;
        replaced) printf '%-50s ~ replaced %s block (%s)\n' "$pretty" "$ORG" "$stats" ;;
    esac
}

# Remove the block from a single file (or report what would be removed).
# Args: $1 = target file
remove_block_from() {
    local target="$1"
    local pretty
    pretty=$(pretty_path "$target")

    if [ ! -f "$target" ]; then
        return
    fi
    if ! has_block "$target"; then
        return
    fi

    local body
    body=$(mktemp)
    extract_block_body "$target" > "$body"
    local stats
    stats=$(content_stats "$body")
    rm -f "$body"

    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s - would remove %s block (%s)\n' "$pretty" "$ORG" "$stats"
        return
    fi

    local stripped="${target}.strip.$$"
    awk -v open_m="$(open_marker | tr -d '\n')" \
        -v close_m="$(close_marker | tr -d '\n')" '
        $0 == open_m { in_block=1; next }
        $0 == close_m && in_block { in_block=0; next }
        in_block { next }
        { print }
    ' "$target" > "$stripped"

    if ! grep -q '[^[:space:]]' "$stripped" 2>/dev/null; then
        rm -f "$stripped" "$target"
        printf '%-50s - removed %s block; file deleted (no other content)\n' "$pretty" "$ORG"
        # Drop the tool dir too if that file was all it held (e.g. ~/.codex).
        [ "$(dirname "$target")" = "$HOME" ] || rmdir "$(dirname "$target")" 2>/dev/null || true
    else
        # Trim a single trailing blank line if we left one above the removed block.
        # (Cosmetic: keeps the file the same shape as before the block was added.)
        sed -e :a -e '/^$/{$d;N;ba' -e '}' "$stripped" > "${stripped}.trim" 2>/dev/null || cp "$stripped" "${stripped}.trim"
        mv "${stripped}.trim" "$stripped"
        atomic_write "$target" "$stripped"
        rm -f "$stripped"
        printf '%-50s - removed %s block (%s)\n' "$pretty" "$ORG" "$stats"
    fi
}

# ---------------------------------------------------------------------------
# Pass orchestration
# ---------------------------------------------------------------------------

# Iterate all home files for one pass, applying or removing the block.
# Args: $1 = "apply" or "remove"
#       $2 = home directory base (HOME on native, WIN_HOME on Windows pass)
#       $3 = "inline" or "import" (mode for Claude/Gemini; Cursor and Codex are always inline)
run_pass() {
    local action="$1"
    local home_base="$2"
    local mode="$3"

    # Files that vary by mode (import vs inline): Claude and Gemini.
    local claude_files=("$home_base/.claude/CLAUDE.md") claude_file claude_dir
    local gemini_file="$home_base/.gemini/GEMINI.md"

    # Files that are always inlined (Cursor, grok, Codex, Xcode Codex).
    local cursor_file="$home_base/AGENTS.md"
    local grok_file="$home_base/.grok/AGENTS.md"
    local codex_file="$home_base/.codex/AGENTS.md"
    local xcode_claude_file="$home_base/Library/Developer/Xcode/CodingAssistant/ClaudeAgentConfig/CLAUDE.md"
    local xcode_codex_file="$home_base/Library/Developer/Xcode/CodingAssistant/codex/AGENTS.md"

    # Native-pass overrides (the Makefile sets these for the canonical pass; we
    # honor them only when the home_base IS the native $HOME).
    if [ "$home_base" = "$HOME" ]; then
        claude_files=()
        while IFS= read -r claude_dir; do
            claude_files+=("$claude_dir/CLAUDE.md")
        done < <(claude_dirs)
        gemini_file="$GEMINI_HOME/GEMINI.md"
        cursor_file="$CURSOR_GLOBAL_FILE"
        grok_file="$GROK_GLOBAL_FILE"
        codex_file="$CODEX_HOME/AGENTS.md"
        xcode_claude_file="$XCODE_CLAUDE_DIR/CLAUDE.md"
        xcode_codex_file="$XCODE_CODEX_DIR/AGENTS.md"
    fi

    local has_xcode=0
    [ -d "$home_base/Library/Developer/Xcode/CodingAssistant" ] && has_xcode=1

    if [ "$action" = "remove" ]; then
        for claude_file in "${claude_files[@]}"; do
            remove_block_from "$claude_file"
        done
        remove_block_from "$gemini_file"
        remove_block_from "$cursor_file"
        remove_block_from "$grok_file"
        remove_block_from "$codex_file"
        if [ "$has_xcode" = "1" ]; then
            remove_block_from "$xcode_claude_file"
            remove_block_from "$xcode_codex_file"
        fi
        return
    fi

    # action = apply (or dry-run, controlled by DRY_RUN flag)

    local import_content inline_content cursor_content
    import_content=$(mktemp); render_import_content "$import_content"
    inline_content=$(mktemp); render_inline_content "$inline_content"
    cursor_content=$(mktemp); render_cursor_content "$cursor_content"
    local source_label
    source_label="$(pretty_path "$SOURCE_AGENTS")"

    if [ "$mode" = "inline" ]; then
        # All home files inlined (Windows-host pass).
        for claude_file in "${claude_files[@]}"; do
            keep_or_remove "$CLAUDE_BLOCK" "$claude_file" "$inline_content" "$source_label"
        done
        keep_or_remove "$GEMINI_BLOCK" "$gemini_file" "$inline_content" "$source_label"
    else
        # @-imports for Claude/Gemini (native pass).
        for claude_file in "${claude_files[@]}"; do
            keep_or_remove "$CLAUDE_BLOCK" "$claude_file" "$import_content"
        done
        keep_or_remove "$GEMINI_BLOCK" "$gemini_file" "$import_content"
    fi

    # Cursor's AGENTS.md does not support @-imports; always inline.
    keep_or_remove "$CURSOR_BLOCK" "$cursor_file" "$cursor_content" "$source_label"

    # grok reads AGENTS.md as plain markdown from ~/.grok, its global rules
    # dir (it doesn't load Cursor's .mdc rules); always inline, core only.
    keep_or_remove "$GROK_BLOCK" "$grok_file" "$inline_content" "$source_label"

    # Codex never supports @-imports; always inline.
    keep_or_remove "$CODEX_BLOCK" "$codex_file" "$inline_content" "$source_label"

    if [ "$has_xcode" = "1" ]; then
        # Xcode Claude can use @-imports (Claude-like), Xcode Codex must inline.
        if [ "$mode" = "inline" ]; then
            apply_block "$xcode_claude_file" "$inline_content" "$source_label"
        else
            apply_block "$xcode_claude_file" "$import_content"
        fi
        apply_block "$xcode_codex_file" "$inline_content" "$source_label"
    fi

    rm -f "$import_content" "$inline_content" "$cursor_content"
}

# ---------------------------------------------------------------------------
# Legacy v1 cleanup
# ---------------------------------------------------------------------------

find_repos() {
    local root="$1"
    [ -n "$root" ] || return 0
    [ -d "$root" ] || return 0
    local real
    real=$(cd "$root" && pwd -P)
    find "$real" \
        \( -name node_modules -o -name .build -o -name Pods -o -name __pycache__ \
           -o -name .tox -o -name .venv -o -name venv -o -name .gradle \
           -o -name DerivedData -o -name .cache \) -prune \
        -o -name .git \( -type d -o -type f \) -print 2>/dev/null
}

# Remove a single .gitignore line (exact, full-line match). If the file becomes
# empty, delete it. Idempotent: a no-op when the line is absent.
remove_gitignore_line() {
    local gitignore="$1"
    local line="$2"
    [ -f "$gitignore" ] && [ -n "$line" ] || return 0
    grep -qxF "$line" "$gitignore" 2>/dev/null || return 0

    local pretty
    pretty=$(pretty_path "$gitignore")

    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s ~ would remove v1 entry: %s\n' "$pretty" "$line"
        return
    fi

    local tmp="${gitignore}.tmp.$$"
    grep -vxF "$line" "$gitignore" > "$tmp" || true
    if [ ! -s "$tmp" ]; then
        rm -f "$tmp" "$gitignore"
        printf '%-50s - removed v1 entry: %s; .gitignore deleted (empty)\n' "$pretty" "$line"
    else
        mv "$tmp" "$gitignore"
        printf '%-50s ~ removed v1 entry: %s\n' "$pretty" "$line"
    fi
}

# Delete a v1 per-project file (symlink or regular). Idempotent.
remove_legacy_file() {
    local f="$1"
    [ -e "$f" ] || [ -L "$f" ] || return 0
    local pretty
    pretty=$(pretty_path "$f")
    if [ "$DRY_RUN" = "1" ]; then
        printf '%-50s - would remove v1 file\n' "$pretty"
        return
    fi
    rm -f "$f"
    printf '%-50s - removed v1 file\n' "$pretty"
}

# Sweep one repo for v1 symlinks (per-pattern) and known gitignore entries.
sweep_repo_legacy() {
    local repo="$1"
    local cursor_rules="$repo/.cursor/rules"
    local jb_rules="$repo/.aiassistant/rules"
    local gitignore="$repo/.gitignore"

    if [ -n "$LEGACY_CURSOR_GLOB" ] && [ -d "$cursor_rules" ]; then
        local f
        while IFS= read -r f; do
            [ -n "$f" ] && remove_legacy_file "$f"
        done < <(find "$cursor_rules" -maxdepth 1 -name "$LEGACY_CURSOR_GLOB" 2>/dev/null || true)
    fi
    if [ -n "$LEGACY_JETBRAINS_GLOB" ] && [ -d "$jb_rules" ]; then
        local f
        while IFS= read -r f; do
            [ -n "$f" ] && remove_legacy_file "$f"
        done < <(find "$jb_rules" -maxdepth 1 -name "$LEGACY_JETBRAINS_GLOB" 2>/dev/null || true)
    fi

    [ -n "$LEGACY_GITIGNORE_CURSOR" ] && remove_gitignore_line "$gitignore" "$LEGACY_GITIGNORE_CURSOR"
    [ -n "$LEGACY_GITIGNORE_JETBRAINS" ] && remove_gitignore_line "$gitignore" "$LEGACY_GITIGNORE_JETBRAINS"
    return 0
}

run_legacy_cleanup() {
    [ -n "$PROJECTS_DIR" ] || return 0
    [ -d "$PROJECTS_DIR" ] || return 0

    local gitdir repo
    while IFS= read -r gitdir; do
        [ -z "$gitdir" ] && continue
        repo="${gitdir%/.git}"
        sweep_repo_legacy "$repo"
    done < <(find_repos "$PROJECTS_DIR")
}

print_conflicts() {
    if [ "${#CONFLICTS[@]}" -gt 0 ]; then
        printf '\n'
        printf 'CONFLICTS - manual intervention required (%d):\n' "${#CONFLICTS[@]}"
        local c
        for c in "${CONFLICTS[@]}"; do
            printf '  %s\n' "$c"
        done
    fi
}

# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

# Print a header line with $ORG identity and which paths we're managing.
print_header() {
    local verb="$1"
    printf '%s: org=%s, source=%s\n' "$verb" "$ORG" "$(pretty_path "$SOURCE_AGENTS")"
    if [ -n "$WIN_HOME" ]; then
        printf '       windows host home detected at %s (dual pass)\n' "$(pretty_path "$WIN_HOME")"
    fi
}

cmd_install() {
    DRY_RUN=0
    init_win_home
    print_header "install"
    run_legacy_cleanup
    run_pass apply "$HOME" import
    if [ -n "$WIN_HOME" ]; then
        run_pass apply "$WIN_HOME" inline
    fi
    print_conflicts
}

cmd_uninstall() {
    DRY_RUN=0
    init_win_home
    print_header "uninstall"
    run_legacy_cleanup
    run_pass remove "$HOME" import
    if [ -n "$WIN_HOME" ]; then
        run_pass remove "$WIN_HOME" inline
    fi
    print_conflicts
}

cmd_dry_run() {
    DRY_RUN=1
    init_win_home
    print_header "dry-run"
    run_legacy_cleanup
    run_pass apply "$HOME" import
    if [ -n "$WIN_HOME" ]; then
        run_pass apply "$WIN_HOME" inline
    fi
    print_conflicts
}

cmd_status() {
    DRY_RUN=1   # status never writes; reuses the no-op rendering path
    init_win_home
    print_header "status"

    # Read-only summary per home file.
    local pretty
    local files=() claude_dir
    while IFS= read -r claude_dir; do
        files+=("$claude_dir/CLAUDE.md")
    done < <(claude_dirs)
    files+=(
        "$GEMINI_HOME/GEMINI.md"
        "$CURSOR_GLOBAL_FILE"
        "$GROK_GLOBAL_FILE"
        "$CODEX_HOME/AGENTS.md"
    )
    [ -d "$XCODE_CLAUDE_DIR" ] || [ -d "$HOME/Library/Developer/Xcode/CodingAssistant" ] && \
        files+=("$XCODE_CLAUDE_DIR/CLAUDE.md" "$XCODE_CODEX_DIR/AGENTS.md")

    local f
    for f in "${files[@]}"; do
        pretty=$(pretty_path "$f")
        if [ ! -f "$f" ] && [ "$(block_mode_for "$f")" = "remove" ]; then
            printf '%-50s = no %s block (plugin mode)\n' "$pretty" "$ORG"
        elif [ ! -f "$f" ]; then
            printf '%-50s ! file missing\n' "$pretty"
        elif has_block "$f"; then
            local body
            body=$(mktemp); extract_block_body "$f" > "$body"
            if [ "$(block_mode_for "$f")" = "remove" ]; then
                printf '%-50s ~ %s block present; plugin mode removes it on install\n' "$pretty" "$ORG"
            else
                printf '%-50s OK %s block present (%s)\n' "$pretty" "$ORG" "$(content_stats "$body")"
            fi
            rm -f "$body"
        elif [ "$(block_mode_for "$f")" = "remove" ]; then
            printf '%-50s = no %s block (plugin mode)\n' "$pretty" "$ORG"
        else
            printf '%-50s -- no %s block\n' "$pretty" "$ORG"
        fi
    done

    if [ -n "$WIN_HOME" ] && [ -d "$WIN_HOME" ]; then
        printf '\nwindows host (%s):\n' "$(pretty_path "$WIN_HOME")"
        for sub in .claude/CLAUDE.md .gemini/GEMINI.md AGENTS.md .codex/AGENTS.md; do
            f="$WIN_HOME/$sub"
            pretty=$(pretty_path "$f")
            if [ ! -f "$f" ]; then
                printf '%-50s ! file missing\n' "$pretty"
            elif has_block "$f"; then
                local body
                body=$(mktemp); extract_block_body "$f" > "$body"
                printf '%-50s OK %s block present (%s)\n' "$pretty" "$ORG" "$(content_stats "$body")"
                rm -f "$body"
            else
                printf '%-50s -- no %s block\n' "$pretty" "$ORG"
            fi
        done
    fi

    # Legacy artifacts still present?
    if [ -n "$PROJECTS_DIR" ] && [ -d "$PROJECTS_DIR" ]; then
        local lingering=0
        local gitdir repo
        while IFS= read -r gitdir; do
            [ -z "$gitdir" ] && continue
            repo="${gitdir%/.git}"
            if [ -n "$LEGACY_CURSOR_GLOB" ] && [ -d "$repo/.cursor/rules" ]; then
                if find "$repo/.cursor/rules" -maxdepth 1 -name "$LEGACY_CURSOR_GLOB" 2>/dev/null | grep -q .; then
                    lingering=$((lingering + 1))
                    continue
                fi
            fi
            if [ -n "$LEGACY_JETBRAINS_GLOB" ] && [ -d "$repo/.aiassistant/rules" ]; then
                if find "$repo/.aiassistant/rules" -maxdepth 1 -name "$LEGACY_JETBRAINS_GLOB" 2>/dev/null | grep -q .; then
                    lingering=$((lingering + 1))
                    continue
                fi
            fi
            if [ -n "$LEGACY_GITIGNORE_CURSOR" ] && [ -f "$repo/.gitignore" ] && \
               grep -qxF "$LEGACY_GITIGNORE_CURSOR" "$repo/.gitignore" 2>/dev/null; then
                lingering=$((lingering + 1))
                continue
            fi
            if [ -n "$LEGACY_GITIGNORE_JETBRAINS" ] && [ -f "$repo/.gitignore" ] && \
               grep -qxF "$LEGACY_GITIGNORE_JETBRAINS" "$repo/.gitignore" 2>/dev/null; then
                lingering=$((lingering + 1))
                continue
            fi
        done < <(find_repos "$PROJECTS_DIR")
        if [ "$lingering" -gt 0 ]; then
            printf '\n%d repo(s) under %s still have v1 artifacts; run `make install` or `make uninstall` to clean them.\n' \
                "$lingering" "$(pretty_path "$PROJECTS_DIR")"
        fi
    fi

    print_conflicts
}

# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

usage() {
    cat <<EOF
usage: $0 {install|uninstall|dry-run|status}

This script is invoked by the agents Makefile with the appropriate environment.
Run \`make help\` from the Makefile directory for user-facing entry points.
EOF
}

case "${1:-}" in
    install)    MODE=install;    cmd_install ;;
    uninstall)  MODE=uninstall;  cmd_uninstall ;;
    dry-run)    MODE=dry-run;    cmd_dry_run ;;
    status)     MODE=status;     cmd_status ;;
    -h|--help|help|"") usage; exit 0 ;;
    *) usage; exit 2 ;;
esac
