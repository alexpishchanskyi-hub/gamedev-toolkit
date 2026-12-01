# 2026-12-01: Haiku, old against shortened skill bodies, all 22 tasks (#34)

Claude Code 2.1.332, `claude-haiku-5-5`, default effort, $2 budget per run, "with" condition,
5 runs per task and version, 220 runs. Both versions ran at the same time. **Old** is the
`feat/34-asmdef-task` commit `f0d5a37`, run from a git worktree. **New** is the same commit
plus shorter bodies for the 8 skills with a checker, 3,367 words in total instead of 7,147.
Nothing else changed.

| Task | Old solved | New solved | Loaded a skill, old / new | Ran a checker, old / new |
| --- | --- | --- | --- | --- |
| `godot-export-check` | 5/5 | 5/5 | 5 / 5 | 5 / 5 |
| `godot-port-player` | 5/5 | 5/5 | 5 / 5 | 0 / 0 |
| `godot-texture-case` | 5/5 | 5/5 | 5 / 5 | 5 / 5 |
| `loc-add-key` | 5/5 | 5/5 | 5 / 5 | 5 / 5 |
| `loc-fix-german` | 5/5 | 5/5 | 5 / 5 | 5 / 5 |
| `loc-playtest-strings` | 4/5 | 5/5 | 5 / 5 | 4 / 5 |
| `loc-polish-counters` | 5/5 | 5/5 | 5 / 5 | 5 / 5 |
| `roblox-hud-placement` | 5/5 | 5/5 | 0 / 1 | 0 / 0 |
| `roblox-modernize` | 5/5 | 5/5 | 5 / 5 | 0 / 0 |
| `roblox-publish-review` | 3/5 | 2/5 | 4 / 4 | 4 / 4 |
| `roblox-shop-remote` | 5/5 | 5/5 | 4 / 4 | 2 / 1 |
| `steam-linux-depot` | 5/5 | 5/5 | 5 / 5 | 5 / 5 |
| `steam-patch-upload` | 5/5 | 5/5 | 5 / 5 | 5 / 5 |
| `steam-upload-prep` | 5/5 | 5/5 | 5 / 5 | 5 / 5 |
| `unity-assembly-split` | 5/5 | 5/5 | 4 / 3 | 4 / 3 |
| `unity-player-build` | 5/5 | 5/5 | 3 / 2 | 3 / 2 |
| `unity-references-broke` | 5/5 | 5/5 | 2 / 3 | 2 / 3 |
| `unity-release-exceptions` | 5/5 | 5/5 | 0 / 2 | 0 / 2 |
| `unity-rename-script` | 5/5 | 5/5 | 3 / 1 | 3 / 1 |
| `unreal-dangling-pointer` | 5/5 | 5/5 | 0 / 0 | 0 / 0 |
| `unreal-gc-crash` | 5/5 | 5/5 | 3 / 3 | 0 / 0 |
| `unreal-repo-setup` | 4/5 | 5/5 | 5 / 5 | 5 / 5 |
| **Total (110 runs each)** | **106** | **107** | **83 / 83** | **67 / 66** |
| Cost | $0.87 | $0.81 | | |

- **The shorter bodies pass #34's bar.** Solved went 106 → 107, no task lost more than one
  run, and cost fell 7%. Runs that loaded one of the 8 shortened skills solved 63/65 with the
  old bodies and 64/66 with the new ones.
- **Agents still find the checker.** Skill loads (83/83) and checker runs (67/66) are the same,
  so the shorter "run the checker" sections still get the scripts run.
- **The failures don't depend on the body.** All five `roblox-publish-review` failures (3 old,
  2 new) fixed the loop and also edited scripts that weren't broken, as in every earlier run.
  Old `loc-playtest-strings/with-5` left the unquoted comma, and old `unreal-repo-setup/with-4`
  removed a project file.
- **Scoring:** one new `unity-release-exceptions` run wrote the `??` fallback as
  `target != null ? target.position : transform.position`, and one old run returned early on
  `target == null`. Both are correct, so the health-bar check now asks for any position set from
  `target.position` behind a Unity null check. Both result sets are rescored with it. The
  published #20 and #34 `minimal` numbers don't change.
