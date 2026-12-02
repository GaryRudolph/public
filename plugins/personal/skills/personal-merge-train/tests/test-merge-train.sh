#!/usr/bin/env bash
# Offline tests for personal-merge-train's scripts: restack.py against throwaway git repos. Needs bash, git and python3.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
exec python3 -I "$here/test_restack.py"
