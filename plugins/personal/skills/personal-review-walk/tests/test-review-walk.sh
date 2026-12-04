#!/usr/bin/env bash
# Offline tests for personal-review-walk's walk_state.py. Needs only bash and python3.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
exec python3 -I "$here/test_walk_state.py"
