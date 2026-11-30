#!/usr/bin/env bash
# Single-repo secrets: SOPS + age files under secrets/<scope>/, per the
# personal secrets standard (standards/secrets/single-repo.md). Usually run
# through secrets.mk; run it from anywhere in the repo.
#
# usage: scripts/secrets.sh <command> [args]
#   encrypt [FILE]              cleartext -> FILE.sops, then delete the cleartext
#   decrypt [FILE]              FILE.sops -> cleartext, mode 0600 (CONFIRM=1 skips the .env prompt)
#   env FILE [KEY]              dotenv, or one value, to stdout, shared.env layered under it
#                               (FORMAT=dotenv prints KEY=value)
#   check [--online]            keyless checks; --online also checks the repo is private
#   clean                       delete cleartext that has a .sops sibling, then check
#   updatekeys [SCOPE]          re-wrap a scope's files (ROTATE=1 also makes a new data key)
#   mint CONTEXT                new CI key: private half to GitHub, public half printed
#   sync ENVIRONMENT SERVICE    write a service's layered dotenv to Secret Manager as
#                               <service>--<KEY>; print --set-secrets bindings
#
# FILE is a path under secrets/ without .sops: prod/api.env, ci/AuthKey_X.p8.
# A consumer's dotenv is read on top of its scope's shared.env, if there is
# one: shared.env first, then <consumer>.env, and the last value for a key wins.
# Written for bash 3.2 (macOS /bin/bash): no associative arrays, no mapfile.
# Never prints a secret value except where `env` is asked for one, and under
# GitHub Actions masks each value it prints (see mask_values).
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
SECRETS_DIR=${SECRETS_DIR:-secrets}
DEPLOY_DIR=${DEPLOY_DIR:-deploy}
dir="$root/$SECRETS_DIR"
umask 077

die() { printf 'error: %s\n' "$*" >&2; exit 1; }
note() { printf '%s\n' "$*" >&2; }

# Membership tests on a captured, newline-separated list, without a pipe. Under
# pipefail, `list | grep -q` fails when grep exits on an early match and the
# writer is still writing (SIGPIPE), so a present item reads as absent.
# has_line LIST ITEM: some line is exactly ITEM. has_key LIST KEY: some line
# starts with KEY=.
nl='
'
has_line() { case "$nl$1$nl" in *"$nl$2$nl"*) return 0 ;; esac; return 1; }
has_key() { case "$nl$1" in *"$nl$2="*) return 0 ;; esac; return 1; }

# sops's dotenv store writes each newline in a value as the two characters \n,
# so a dotenv value is one line. Secret Manager must hold the real newlines, as
# an @estate value (read with --extract) does. awk, not printf %b, which would
# also expand \t, \x41 and the rest. sops loads a literal \n the same way, so
# a plain value can't hold the two characters backslash-n: a one-line JSON
# credential with \n escapes is stored with real newlines.
unescape_newlines() { printf '%s' "$1" | awk '{ gsub(/\\n/, "\n"); printf "%s", $0 }'; }

[ -d "$dir" ] || die "$SECRETS_DIR/ not found under $root"
[ -f "$dir/.sops.yaml" ] || die "$SECRETS_DIR/.sops.yaml not found"
cd "$dir"

# sops on macOS looks in ~/Library/Application Support; people keep keys in
# ~/.config/sops/age/keys.txt, so point sops there when nothing else is set.
if [ -z "${SOPS_AGE_KEY:-}" ] && [ -z "${SOPS_AGE_KEY_FILE:-}" ]; then
    f="${XDG_CONFIG_HOME:-$HOME/.config}/sops/age/keys.txt"
    [ -f "$f" ] && export SOPS_AGE_KEY_FILE="$f"
fi

file_type() { case "$1" in *.env) printf 'dotenv' ;; *) printf 'binary' ;; esac; }

# "scope recipient name" for every key in every creation rule. Handles the
# kit's layout: `path_regex: ^<scope>/`, then age keys as `&name age1...`
# anchors, `*name` aliases, or plain age1 strings.
rules() {
    awk '
        { sub(/#.*/, "") }
        /path_regex:/ {
            scope = "?"
            if (match($0, /\^[a-z0-9][a-z0-9-]*\//)) scope = substr($0, RSTART + 1, RLENGTH - 2)
            next
        }
        /\*[A-Za-z0-9_-]+/ && !/age1/ {
            match($0, /\*[A-Za-z0-9_-]+/); n = substr($0, RSTART + 1, RLENGTH - 1)
            print scope, (n in key ? key[n] : "unknown-alias-" n), n
            next
        }
        /age1[0-9a-z]+/ {
            n = "-"
            if (match($0, /&[A-Za-z0-9_-]+/)) n = substr($0, RSTART + 1, RLENGTH - 1)
            line = $0
            while (match(line, /age1[0-9a-z]+/)) {
                k = substr(line, RSTART, RLENGTH)
                if (n != "-") key[n] = k
                print scope, k, n
                line = substr(line, RSTART + RLENGTH)
            }
        }
    ' .sops.yaml
}

scopes() { rules | awk '{print $1}' | sort -u; }
is_scope() { scopes | grep -qx "$1"; }
# A deploy environment is a scope with config in deploy/<scope>.env. Other
# non-ci scopes are GitHub environments for one privileged job (terraform-prod).
deploy_scopes() {
    local s list
    list=$(scopes) || return 1
    for s in $list; do [ "$s" != ci ] && [ -f "$root/$DEPLOY_DIR/$s.env" ] && echo "$s"; done
    return 0
}

file_recipients() {
    if [ "$(file_type "${1%.sops}")" = dotenv ]; then
        sed -n 's/^sops_age__list_[0-9]*__map_recipient=//p' "$1"
    else
        grep -o '"recipient": *"age1[0-9a-z]*"' "$1" | grep -o 'age1[0-9a-z]*'
    fi | sort -u
}

is_sops_output() { grep -qE '^sops_version=|"sops": *\{' "$1"; }

# Logical path (under secrets/, no .sops) from whatever the caller passed.
logical() {
    local f="${1#./}"
    f="${f#$SECRETS_DIR/}"
    printf '%s' "${f%.sops}"
}

# Every file under a scope folder, as logical paths: ciphertext or cleartext.
# Both fail if the scopes can't be read or find fails on any scope, not only
# the last, so a caller never acts on a partial list.
cipher_files() {
    local s list
    list=$(scopes) || return 1
    for s in $list; do
        if [ -d "$s" ]; then find "$s" -type f -name '*.sops' ! -name '*.tmp.*' || return 1; fi
    done | sort
}
clear_files() {
    local s list
    list=$(scopes) || return 1
    for s in $list; do
        if [ -d "$s" ]; then find "$s" -type f ! -name '*.sops' ! -name '*.tmp.*' || return 1; fi
    done | sort
}

decrypt_to_stdout() {
    local t
    t=$(file_type "${1%.sops}")
    sops -d --input-type "$t" --output-type "$t" "$1"
}

# --- commands --------------------------------------------------------------

cmd_encrypt() {
    local sel="${1:-}" f t tmp list
    if [ -n "$sel" ]; then list=$(logical "$sel"); else list=$(clear_files) || die "cannot list cleartext: find failed, or .sops.yaml can't be read"; fi
    [ -n "$list" ] || { note "no cleartext to encrypt"; return 0; }
    while IFS= read -r f <&3; do
        [ -n "$f" ] || continue
        [ -f "$f" ] || die "$SECRETS_DIR/$f doesn't exist"
        case "$f" in */*) ;; *) die "$f isn't in a scope folder (ci/, <env>/)" ;; esac
        is_scope "${f%%/*}" || die "$f: no creation rule for scope ${f%%/*}/ in .sops.yaml"
        is_sops_output "$f" && die "$f is already SOPS output; decrypt it instead of encrypting again"
        t=$(file_type "$f")
        tmp="$f.sops.tmp.$$"
        if sops -e --filename-override "$f.sops" --input-type "$t" --output-type "$t" "$f" > "$tmp"; then
            mv "$tmp" "$f.sops"
            rm -f "$f"
            note "encrypted $SECRETS_DIR/$f.sops"
        else
            rm -f "$tmp"
            die "cannot encrypt $f"
        fi
    done 3<<<"$list"
}

cmd_decrypt() {
    local sel="${1:-}" f c tmp list has_env=no ans
    if [ -n "$sel" ]; then
        list=$(logical "$sel")
        [ -f "$list.sops" ] || die "$SECRETS_DIR/$list.sops doesn't exist"
    else
        list=$(cipher_files | sed 's/\.sops$//') || die "cannot list ciphertext: find failed, or .sops.yaml can't be read"
    fi
    [ -n "$list" ] || { note "nothing to decrypt"; return 0; }
    while IFS= read -r f <&3; do case "$f" in *.env) has_env=yes ;; esac; done 3<<<"$list"
    if [ "$has_env" = yes ] && [ "${CONFIRM:-}" != 1 ]; then
        [ -t 0 ] || die "decrypting a .env writes cleartext to disk; re-run with CONFIRM=1 (code should use secrets-env)"
        printf 'This writes cleartext secrets to disk. Code should use secrets-env instead.\nType "yes" to continue: ' >&2
        read -r ans || ans=""
        [ "$ans" = yes ] || die "aborted"
    fi
    while IFS= read -r f <&3; do
        [ -n "$f" ] || continue
        c="$f.sops"
        tmp="$f.tmp.$$"
        if ! decrypt_to_stdout "$c" > "$tmp" 2>/dev/null; then
            rm -f "$tmp"
            if [ -n "$sel" ]; then die "cannot decrypt $c with the keys available"; fi
            note "skip $SECRETS_DIR/$c (no key here opens it)"
            continue
        fi
        if [ -f "$f" ]; then
            if cmp -s "$tmp" "$f"; then
                rm -f "$tmp"; note "unchanged $SECRETS_DIR/$f"; continue
            fi
            rm -f "$tmp"
            die "$SECRETS_DIR/$f exists and differs from $c; encrypt it or delete it first"
        fi
        mv "$tmp" "$f"
        chmod 600 "$f"
        note "decrypted $SECRETS_DIR/$f"
    done 3<<<"$list"
}

# Merge dotenv on stdin, keeping each key's first position and its last value.
merge_last_wins() {
    awk '
        /^[[:space:]]*(#|$)/ { next }
        {
            k = substr($0, 1, index($0, "=") - 1)
            if (!(k in v)) order[++n] = k
            v[k] = substr($0, index($0, "=") + 1)
        }
        END { for (i = 1; i <= n; i++) print order[i] "=" v[order[i]] }
    '
}

# A consumer's layered dotenv: <scope>/shared.env.sops, then <scope>/<x>.env.sops.
# The consumer's own file must exist (it may be empty); shared.env is optional.
layered() {
    local f="$1" shared
    case "$f" in */*) ;; *) die "$f isn't in a scope folder" ;; esac
    case "$f" in *.env) ;; *) die "$f isn't a .env file; use secrets-decrypt for binary files" ;; esac
    [ -f "$f.sops" ] || die "$SECRETS_DIR/$f.sops doesn't exist"
    shared="${f%/*}/shared.env"
    {
        if [ "$f" != "$shared" ] && [ -f "$shared.sops" ]; then
            decrypt_to_stdout "$shared.sops" || die "cannot decrypt $shared.sops"
            echo
        fi
        decrypt_to_stdout "$f.sops" || die "cannot decrypt $f.sops"
    } | merge_last_wins
}

# Under GitHub Actions, register every value with the runner's log masker
# before printing it. The mask goes to stderr: callers capture stdout
# ($(...)) or redirect it, so a mask there would never reach the runner and
# would end up inside the value. The runner reads workflow commands from the
# step's stderr as well as its stdout. Each value is masked as printed and,
# since dotenv escapes newlines as \n, also line by line as it reads once
# unescaped, and without surrounding quotes. The runner percent-decodes
# command data, so % and CR are encoded or the wrong string gets masked.
# usage: mask_values raw "$value"; mask_values dotenv "$dotenv_lines". The
# mode is always given, so a value can't be taken for it. Takes arguments,
# not stdin, so nothing writes into a pipe it may not read. A line split out
# of a multi-line value (trailing CR dropped) is masked only from 4
# characters, so a `{` or `}` line doesn't blank every brace in the log; the
# whole value is always masked, as printed and trimmed of whitespace. The
# masks start on a fresh line, since stderr may hold an unterminated line
# (a progress bar) that would swallow the command.
mask_values() {
    [ "${GITHUB_ACTIONS:-}" = true ] || return 0
    local dotenv=0
    case "$1" in raw) ;; dotenv) dotenv=1 ;; *) echo "mask_values: mode must be raw or dotenv" >&2; return 1 ;; esac
    printf '%s\n' "$2" | awk -v dotenv="$dotenv" '
        BEGIN { print "" }
        function esc(s) { gsub(/%/, "%25", s); gsub(/\r/, "%0D", s); return s }
        function emit(s) { if (s ~ /[^[:space:]]/ && !(s in seen)) { seen[s] = 1; print "::add-mask::" esc(s) } }
        function one(s,   n, i, p, q) {
            emit(s)
            gsub(/^[[:space:]]+|[[:space:]]+$/, "", s)
            emit(s)
            q = substr(s, 1, 1)
            if (length(s) > 1 && (q == "\"" || q == "\047") && substr(s, length(s)) == q) { s = substr(s, 2, length(s) - 2); emit(s) }
            n = split(s, p, /\\n/)
            if (n > 1) for (i = 1; i <= n; i++) { sub(/\r$/, "", p[i]); if (length(p[i]) >= 4) emit(p[i]) }
        }
        dotenv && /^[[:space:]]*(#|$)/ { next }
        dotenv { if (index($0, "=") == 0) next; one(substr($0, index($0, "=") + 1)); next }
        { one($0) }
    ' >&2
}

cmd_env() {
    local f k="${2:-}" merged v
    [ -n "${1:-}" ] || die "FILE is required, e.g. FILE=prod/api.env"
    f=$(logical "$1")
    merged=$(layered "$f") || exit 1
    if [ -z "$k" ]; then
        [ -n "$merged" ] || return 0
        mask_values dotenv "$merged"
        printf '%s\n' "$merged"
        return
    fi
    printf '%s' "$k" | grep -Eq '^[A-Z][A-Z0-9_]*$' || die "KEY '$k' isn't an UPPER_SNAKE name"
    has_key "$merged" "$k" || die "$k isn't in $f or its shared.env"
    v=$(printf '%s\n' "$merged" | sed -n "s/^$k=//p" | tail -1)
    mask_values raw "$v"
    if [ "${FORMAT:-}" = dotenv ]; then printf '%s=%s\n' "$k" "$v"; else printf '%s\n' "$v"; fi
}

cmd_check() {
    local bad=0 s f k want have first files keys envs upper tracked ciphers left
    err() { printf '  FAIL  %s\n' "$*" >&2; bad=1; }

    if grep -Eq '^[[:space:]]*-?[[:space:]]*(encrypted_regex|unencrypted_regex|encrypted_suffix|unencrypted_suffix|encrypted_comment_regex|unencrypted_comment_regex|mac_only_encrypted):' .sops.yaml; then
        err ".sops.yaml leaves some values unencrypted (encrypted_regex, *_suffix or mac_only_encrypted); encrypt everything"
    fi
    grep -q '<[a-z-]*-age-public-key>' .sops.yaml && err ".sops.yaml still has placeholder keys"
    [ -n "$(scopes)" ] || err ".sops.yaml has no creation rule with path_regex ^<scope>/"
    rules | grep -q 'unknown-alias-' && err ".sops.yaml uses an alias with no anchor above it"
    for s in $(scopes); do
        rules | awk -v s="$s" '$1 == s && $3 == "breakglass"' | grep -q . || err "scope $s/: break-glass (&breakglass) isn't a recipient"
    done

    envs=$(deploy_scopes) || err "cannot read the deploy environments from .sops.yaml"

    # Only ciphertext is tracked under a scope folder. Every listing below
    # fails closed: one that can't run fails the check, so a scan never
    # passes on files it didn't see.
    tracked=$(git -c core.quotePath=false ls-files) || err "cannot list tracked files: git ls-files failed"
    while IFS= read -r f <&3; do
        case "$f" in */*) case "$f" in *.sops) ;; *) err "tracked cleartext: $SECRETS_DIR/$f" ;; esac ;; esac
    done 3<<<"$tracked"

    ciphers=$(find . -mindepth 2 -type f -name '*.sops' ! -name '*.tmp.*' | sed 's|^\./||' | sort) \
        || err "cannot list $SECRETS_DIR/'s ciphertext: find failed"
    while IFS= read -r f <&3; do
        [ -n "$f" ] || continue
        s=${f%%/*}
        if ! is_scope "$s"; then err "$f: $s/ has no creation rule"; continue; fi
        want=$(rules | awk -v s="$s" '$1 == s {print $2}' | sort -u)
        have=$(file_recipients "$f")
        [ "$want" = "$have" ] || err "$f: recipients differ from the $s/ rule (run secrets-updatekeys SCOPE=$s)"
        case "$f" in
            *.env.sops)
                printf '%s' "${f##*/}" | grep -Eq '^[a-z0-9]+(-[a-z0-9]+)*\.env\.sops$' \
                    || err "$f: name it for its consumer, in lowercase kebab-case with single hyphens (api.env)"
                while IFS= read -r line; do
                    case "$line" in ''|'#'*|sops_*) continue ;; esac
                    k=${line%%=*}
                    printf '%s' "$k" | grep -Eq '^[A-Z][A-Z0-9_]*$' || err "$f: key '$k' isn't UPPER_SNAKE"
                    case "${line#*=}" in 'ENC['*) ;; *) err "$f: $k isn't encrypted" ;; esac
                    for e in $envs; do
                        upper=$(printf '%s' "$e" | tr 'a-z-' 'A-Z_')
                        case "_${k}_" in *"_${upper}_"*) err "$f: key '$k' names an environment; the folder says that" ;; esac
                    done
                done < "$f"
                ;;
        esac
    done 3<<<"$ciphers"

    # Every deploy environment folder has the same files with the same keys.
    first=""
    for s in $envs; do
        [ -d "$s" ] || continue
        files=$(cd "$s" && find . -type f -name '*.env.sops' | sed 's|^\./||' | sort) \
            || { err "cannot list $s/'s files: find failed"; continue; }
        keys=$(while IFS= read -r f <&3; do
            [ -n "$f" ] || continue
            printf '%s: ' "$f"; grep -v '^sops_' "$s/$f" | grep '=' | sed 's/=.*//' | sort | tr '\n' ' '; echo
        done 3<<<"$files")
        if [ -z "$first" ]; then first="$s"; want_keys="$keys"; continue; fi
        [ "$keys" = "$want_keys" ] || err "$s/ and $first/ don't have the same files and keys"
    done

    if [ "${1:-}" = --online ]; then
        command -v gh >/dev/null 2>&1 || err "gh is needed for the online check"
        [ "$(cd "$root" && gh repo view --json isPrivate -q .isPrivate 2>/dev/null)" = true ] \
            || err "the repo isn't private (or gh can't tell); a public repo keeps no $SECRETS_DIR/ folder"
    fi

    left=$(clear_files | sed "s/.*/'&'/" | tr '\n' ' ') || err "cannot list $SECRETS_DIR/'s cleartext: find failed, or .sops.yaml can't be read"
    [ -n "$left" ] && note "  note  cleartext on disk (gitignored): $left"
    [ "$bad" = 0 ] || die "secrets check failed"
    note "secrets check ok"
}

cmd_clean() {
    local f list left=""
    list=$(clear_files) || die "cannot list cleartext: find failed, or .sops.yaml can't be read"
    while IFS= read -r f <&3; do
        [ -n "$f" ] || continue
        if [ -f "$f.sops" ]; then rm -f "$f"; note "removed $SECRETS_DIR/$f"
        else left="$left '$f'"; fi
    done 3<<<"$list"
    [ -z "$left" ] || die "not encrypted yet:$left (secrets-encrypt them, or delete them)"
    cmd_check
}

cmd_updatekeys() {
    local s="${1:-}" f t list
    [ -z "$s" ] || is_scope "$s" || die "no creation rule for scope $s/"
    list=$(cipher_files) || die "cannot list ciphertext: find failed, or .sops.yaml can't be read"
    [ -z "$s" ] || list=$(printf '%s\n' "$list" | grep "^$s/" || true)
    while IFS= read -r f <&3; do
        [ -n "$f" ] || continue
        t=$(file_type "${f%.sops}")
        sops updatekeys -y --input-type "$t" "$f" >/dev/null 2>&1 || die "updatekeys failed on $f (needs a key that opens it)"
        if [ "${ROTATE:-}" = 1 ]; then
            sops rotate -i --input-type "$t" --output-type "$t" "$f" || die "rotate failed on $f"
        fi
        note "updated $SECRETS_DIR/$f${ROTATE:+ (new data key)}"
    done 3<<<"$list"
}

cmd_mint() {
    local ctx="${1:-}" repo name flag key priv pub
    command -v gh >/dev/null 2>&1 || die "gh is required"
    repo=${REPO:-$(cd "$root" && gh repo view --json nameWithOwner -q .nameWithOwner)}
    [ -n "$repo" ] || die "can't tell the repo; set REPO=<org>/<repo>"
    case "$ctx" in
        actions|agents|codespaces|dependabot) flag="--app $ctx" ;;
        env-?*)
            name=${ctx#env-}
            printf '%s' "$name" | grep -Eq '^[A-Za-z0-9._-]+$' || die "environment name '$name' has characters GitHub doesn't allow"
            flag="--env $name"
            ;;
        *) die "CONTEXT must be actions, env-<env>, agents, codespaces or dependabot" ;;
    esac
    key=$(age-keygen 2>/dev/null)
    priv=$(printf '%s\n' "$key" | grep '^AGE-SECRET-KEY-')
    pub=$(printf '%s\n' "$key" | age-keygen -y)
    # shellcheck disable=SC2086
    printf '%s' "$priv" | gh secret set SOPS_AGE_KEY -R "$repo" $flag
    key=""; priv=""
    printf 'identity: %s__%s\npublic:   %s\n' "${repo##*/}" "$ctx" "$pub"
    printf 'next: add it to %s/.sops.yaml as &%s under its scope, then make secrets-updatekeys SCOPE=<scope>\n' \
        "$SECRETS_DIR" "$(printf '%s' "$ctx" | tr '-' '_')"
}

cmd_sync() {
    local env="${1:-}" svc="${2:-}" project prefix line k v other ov hits vals secret name ver envs out=""
    [ -n "$env" ] && [ -n "$svc" ] || die "usage: sync ENVIRONMENT SERVICE"
    envs=$(deploy_scopes) || die "cannot read the deploy environments from .sops.yaml"
    has_line "$envs" "$env" || die "$env/ isn't a deploy environment (needs a creation rule and $DEPLOY_DIR/$env.env)"
    [ "$svc" != shared ] || die "shared.env isn't a service; it's layered under each one"
    project=${GOOGLE_CLOUD_PROJECT:-}
    [ -n "$project" ] || die "GOOGLE_CLOUD_PROJECT isn't set (load deploy/$env.env)"
    # Store secrets are per service, so a service that overrides a shared key
    # never collides with one that doesn't. STORE_PREFIX= (empty) keeps bare
    # names, for a Firebase Functions codebase that reads secrets by name.
    prefix=${STORE_PREFIX-${svc}--}
    command -v gcloud >/dev/null 2>&1 || die "gcloud is required"

    tmp=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/secrets-sync.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT
    mkdir "$tmp/v"

    layered "$env/$svc.env" > "$tmp/mine" || exit 1
    while IFS= read -r line; do
        case "$line" in ''|'#'*) continue ;; esac
        k=${line%%=*}; v=${line#*=}
        if [ "$v" = "@estate" ]; then
            vals=""; hits=0
            for other in "${ESTATE_DIST:-$root/_secrets/dist}/$env"/*.env.sops; do
                [ -f "$other" ] || continue
                ov=$(sops -d --input-type dotenv --output-type dotenv --extract "[\"$k\"]" "$other" 2>/dev/null) || continue
                if [ "$hits" -gt 0 ] && [ "$ov" != "$vals" ]; then die "$k: estate files disagree"; fi
                vals=$ov; hits=$((hits + 1))
            done
            [ "$hits" -gt 0 ] || die "$k is @estate, but no estate file this key opens has it"
            v=$vals
        else
            v=$(unescape_newlines "$v")
        fi
        printf '%s' "$v" > "$tmp/v/$k"
    done < "$tmp/mine"

    for k in $(ls "$tmp/v" | sort); do
        secret="$prefix$k"
        gcloud secrets describe "$secret" --project="$project" >/dev/null 2>&1 \
            || die "store secret $secret doesn't exist in $project; create it in infrastructure code"
        v=$(cat "$tmp/v/$k")
        if [ "$(gcloud secrets versions access latest --secret="$secret" --project="$project" 2>/dev/null || true)" = "$v" ]; then
            name=$(gcloud secrets versions describe latest --secret="$secret" --project="$project" --format='value(name)')
            note "$secret: unchanged (version ${name##*/})"
        else
            name=$(printf '%s' "$v" | gcloud secrets versions add "$secret" --project="$project" --data-file=- --format='value(name)') \
                || die "cannot add a version to $secret"
            note "$secret: added version ${name##*/}"
        fi
        ver=${name##*/}
        out="${out:+$out,}$k=$secret:$ver"
    done
    printf '%s\n' "$out"
}

cmd=${1:-}
[ $# -gt 0 ] && shift
case "$cmd" in
    encrypt)    cmd_encrypt "$@" ;;
    decrypt)    cmd_decrypt "$@" ;;
    env)        cmd_env "$@" ;;
    check)      cmd_check "$@" ;;
    clean)      cmd_clean ;;
    updatekeys) cmd_updatekeys "$@" ;;
    mint)       cmd_mint "$@" ;;
    sync)       cmd_sync "$@" ;;
    *) die "usage: secrets.sh encrypt|decrypt|env|check|clean|updatekeys|mint|sync (see the header)" ;;
esac
