---
name: steam-release-checklist
description: Checks a game build before it goes to Steam - SteamPipe app_build/depot_build .vdf scripts (syntax, AppID, ContentRoot, depots, SetLive "default", FileMappings that match nothing, files no depot uploads because Recursive is off), files that shouldn't ship (steam_appid.txt, .pdb/.dSYM debug symbols, Unity _DoNotShip folders, logs), two depots that upload the same build (a depot script copied from another platform), a missing executable, and store/library art (capsule sizes since the 2024 change, old sizes Steam rejects, screenshots, transparent library logo, icons). Also covers the release timeline (two weeks of Coming Soon, review times), SteamCMD uploads and capsule art rules. Use when preparing a Steam release or update, writing or debugging SteamPipe build scripts, when steamcmd uploads the wrong files, before submitting the store page or build for review, or when the user asks what's left before launching on Steam.
license: MIT
compatibility: Python 3.10+, standard library only. Needs no steamcmd or Steamworks login and uploads nothing.
metadata:
  author: gamedev-toolkit
  version: "0.1.0"
---

# Steam release checklist

Most Steam launch problems are mechanical: a build script that maps the wrong folder,
`steam_appid.txt` or debug symbols in the depot, a capsule at the old size. Run the checker
before every upload and fix every error it reports.

## Run the checker

`${CLAUDE_SKILL_DIR}` is this skill's folder, where its scripts are. Run the commands from the
project folder as shown, without searching for the script. If the variable was not filled
in, use the base directory shown when the skill loaded.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/steam_check.py" steam/scripts                           # every app_build*.vdf in the folder
python "${CLAUDE_SKILL_DIR}/scripts/steam_check.py" steam/scripts/app_build_1234560.vdf --assets marketing/steam
python "${CLAUDE_SKILL_DIR}/scripts/steam_check.py" --build Builds/Windows                  # a build folder, no scripts yet
python "${CLAUDE_SKILL_DIR}/scripts/steam_check.py" steam/scripts --json
python "${CLAUDE_SKILL_DIR}/scripts/steam_check.py" steam/scripts --format github           # PR annotations in CI
```

Exit code `0` = no errors, `1` = errors, `2` = nothing to check. It resolves the scripts the
way SteamPipe does (`ContentRoot` relative to the script file, `LocalPath` wildcards,
`Recursive`, `FileExclusion`) and never runs steamcmd. Each finding names the file and says
how to fix it. Re-run until it exits 0.

What the messages don't say:

- Exclude debug symbols (`.pdb`, `.dSYM`) from depots, but keep them in your own archive for
  crash reports.
- The artwork check sorts images by exact pixel size. The library logo needs `logo` in its
  file name, because its size can vary.
- Test a script change with `"Preview" "1"` first: steamcmd writes logs and a manifest to
  `BuildOutput` and uploads nothing.

## Rules for agents

1. **Never log in to Steam, upload, or set a build live for the user.** Don't ask for or
   type their Steam password or Steam Guard code. Give them the command and let them run it.
2. Releasing, pricing and setting a build live on the default branch are the user's
   decisions. Explain them, but don't do them.
3. Don't delete files from the build folder. Propose a `FileExclusion` or moving the file,
   and ask first.
4. Before a release, run the checker with `--assets`, fix every error, then go through the
   release timeline with the user.

## Reference

- [references/build-scripts.md](references/build-scripts.md): a build script that passes, and
  depot layout. Read it when writing a SteamPipe script from scratch.
- [references/release.md](references/release.md): uploading with steamcmd and Steam Guard, the
  release timeline and review times, and keeping patches small. Read it when the user asks
  what's left before launch, how to upload, or why patches are big.
- [references/artwork.md](references/artwork.md): store and library art sizes since August
  2024, and what capsules may show. Read it before making or checking store art.
