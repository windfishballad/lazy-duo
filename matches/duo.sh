#!/bin/bash
# The duo as one UCI engine. SF, LC0, LC0_CONFIG: the two programs and the settings of lc0
exec nice python3 "$(dirname "$0")/../duo.py" --sf "${SF:?}" --lc0 "${LC0:?} dag-preview --config=${LC0_CONFIG:?} --threads=2 --minibatch-size=64 --hash=200 --preload" "$@"
