#!/usr/bin/env bash
# Offline tests for personal-merge-train's scripts: restack.py moved to personal-plan-orchestrate (this skill is retired
# next, with this glue), so run its test from there. Needs bash, git and python3.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
exec python3 -I "$here/../../personal-plan-orchestrate/tests/test_restack.py"
