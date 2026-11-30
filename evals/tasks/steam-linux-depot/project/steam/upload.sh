#!/usr/bin/env bash
# Uploads build/ to the "rc" branch for the release candidate. QA checks it on Windows and the Steam Deck,
# then we set it live on default in Steamworks.
set -euo pipefail
cd "$(dirname "$0")"
steamcmd +login "$STEAM_BUILD_USER" +run_app_build "$PWD/scripts/app_build_3105520.vdf" +quit
