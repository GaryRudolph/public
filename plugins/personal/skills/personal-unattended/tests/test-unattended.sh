#!/usr/bin/env bash
# Offline tests for personal-unattended's sitting_facts.py. Needs only bash and python3.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
exec python3 -I "$here/test_sitting_facts.py" "$here/../scripts"
