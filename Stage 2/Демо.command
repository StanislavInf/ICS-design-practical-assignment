#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec python3 -B "./Прототип/app.py" --open --temporary --port 0
