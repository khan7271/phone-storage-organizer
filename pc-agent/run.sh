#!/bin/sh
# Phone Storage Organizer - PC agent (Linux/Mac)
# Builds a phone storage report. Nothing is deleted from the phone.
cd "$(dirname "$0")" || exit 1
exec python3 pc_agent.py "$@"
