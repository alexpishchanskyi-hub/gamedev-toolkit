#!/usr/bin/env bash
# Uploads build/ to the beta branch. Make it live on default in Steamworks after QA.
set -euo pipefail
cd "$(dirname "$0")"
steamcmd +login "$STEAM_BUILD_USER" +run_app_build "$PWD/scripts/app_build_2208310.vdf" +quit
