#!/usr/bin/env bash
# The agent allowlist installer is allowlists.py beside this file; its
# docstring has what it writes, the env it reads and the subcommands. This
# wrapper keeps `bash lib/allowlists.sh <subcommand>` working for the Makefile
# and the tests, and passes its own name on for the usage text.
#
# It imports allowlists.py rather than running it as a script so Python can
# reuse the compiled module (lib/__pycache__/, gitignored): compiling it on
# every run would cost more than the rest of a typical run. The lib dir goes
# last on sys.path, after the standard library, which -I keeps free of
# PYTHON* variables and the user's site-packages.
case "${BASH_SOURCE[0]}" in
    */*) lib_dir="${BASH_SOURCE[0]%/*}" ;;
    *)   lib_dir=. ;;
esac
ALLOWLISTS_PROG="$0" exec python3 -I -c '
import sys
sys.path.append(sys.argv.pop(1))
import allowlists
sys.exit(allowlists.main())
' "$lib_dir" "$@"
