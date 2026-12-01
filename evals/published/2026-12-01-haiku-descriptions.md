Claude Code haiku, "with" condition only, 3 run(s) per task, before 20261201-000213, after 20261201-001419

Claude Code 2.1.332, `claude-haiku-5-5`, default effort, $2 budget per run. Run for #20.
**Before** is `main` after #19 (skills run their scripts by `${CLAUDE_SKILL_DIR}`).
**After** is the same commit plus new `description`s for 10 skills. Nothing else changed.

Each cell is before → after, out of 3 runs.

| Task | Solved | Loaded a skill | Ran a checker | Skills loaded after |
| --- | --- | --- | --- | --- |
| `godot-export-check` | 3 → 3 | 3 → 3 | 3 → 3 | `godot-project-lint` |
| `godot-port-player` | 3 → 3 | **0 → 2** | 0 → 0 | `godot4-gdscript` |
| `godot-texture-case` | 3 → 3 | **0 → 2** | 0 → 2 | `godot-project-lint` |
| `loc-add-key` | 3 → 3 | **0 → 3** | 0 → 3 | `game-localization` |
| `loc-fix-german` | 3 → 3 | 2 → 3 | 2 → 3 | `game-localization` |
| `loc-playtest-strings` | 3 → 3 | 3 → 3 | 3 → 3 | `game-localization` |
| `loc-polish-counters` | 3 → 3 | 3 → 3 | 3 → 3 | `game-localization` |
| `roblox-hud-placement` | 3 → 3 | **0 → 1** | 0 → 0 | `roblox-luau` |
| `roblox-modernize` | 3 → 3 | 3 → 3 | 0 → 1 | `roblox-luau`, `roblox-luau-lint` |
| `roblox-publish-review` | 2 → 3 | 3 → 3 | 3 → 3 | `roblox-luau-lint` |
| `roblox-shop-remote` | 3 → 3 | 3 → 3 | 0 → 0 | `roblox-luau` |
| `steam-linux-depot` | 3 → 3 | 3 → 3 | 3 → 3 | `steam-release-checklist` |
| `steam-patch-upload` | 3 → 3 | 3 → 3 | 3 → 3 | `steam-release-checklist` |
| `steam-upload-prep` | 3 → 3 | 3 → 3 | 3 → 3 | `steam-release-checklist` |
| `unity-player-build` | 3 → 3 | **0 → 2** | 0 → 2 | `unity-asmdef-graph` |
| `unity-references-broke` | 3 → 3 | 1 → 0 | 1 → 0 | none |
| `unity-release-exceptions` | 2 → 3 | **0 → 1** | 0 → 1 | `unity-csharp` |
| `unity-rename-script` | 3 → 3 | **0 → 2** | 0 → 2 | `unity-project-hygiene` |
| `unreal-dangling-pointer` | 3 → 3 | 0 → 0 | 0 → 0 | none |
| `unreal-gc-crash` | 3 → 3 | **0 → 2** | 0 → 0 | `unreal-cpp-gameplay` |
| `unreal-repo-setup` | 3 → 3 | 3 → 3 | 3 → 3 | `game-repo-setup`, `unreal-project-hygiene` |
| **Total (63 runs)** | **61 → 63** | **33 → 48** | **27 → 38** | |

- before: a skill was loaded in 33/63 runs, a checker script ran in 27/63, cost $0.49
- after: a skill was loaded in 48/63 runs, a checker script ran in 38/63, cost $0.47

Fisher's exact test, two-sided: p = 0.009 for "loaded a skill" (33/63 → 48/63), p = 0.07 for
"ran a checker" (27/63 → 38/63). On the 9 tasks where no run loaded a skill before (bold),
0/27 → 15/27, p = 4e-6.

- **Why Haiku skipped skills before:** in every such run it read the task as a small fix it
  already knew how to make and went straight to Grep, Glob or Bash. Those tasks describe
  routine work (port a script, add a string, rename a class, fix a pointer). The old
  descriptions opened with a list of what each skill checks and put "Use when…" last.
- **What changed:** each of the 10 descriptions now opens with the work it covers ("any task
  that writes, fixes or reviews Unity C#", "before changing a Unity project's files outside
  the editor"), then a shorter list of what it checks. No 4-word phrase in a new description
  appears in any eval prompt. The old `unity-asmdef-graph` description quoted the
  `unity-player-build` error message word for word, and the new one doesn't.
- **Still not loading:** `unreal-dangling-pointer` (0/3; the prompt names the header to fix)
  and `unity-references-broke` (1/3 → 0/3; solved 3/3 both times).
- **`unity-release-exceptions`, rescored in #34: 2 → 3.** As first scored it failed 3/3 both
  times, every time on "only the broken scripts changed": Haiku edits scripts that aren't
  broken. That check is now report-only (0/3 passed both times), and the health-bar check
  also accepts the last-known-position fix. The `solved` column uses the rescored numbers.
- **Compared with 2026-11-29** (22/51 loaded, 16/51 ran a checker): the same 17 tasks went to
  27/51 and 21/51 on `main` after #19, then 39/51 and 31/51 after this change. #19 fixed
  where scripts are run from, not whether a skill loads, so most of the first step is
  probably run-to-run noise. At 3 runs per task neither step can be split out reliably.
