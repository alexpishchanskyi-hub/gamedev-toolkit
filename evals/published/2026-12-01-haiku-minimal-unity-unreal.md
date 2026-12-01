# 2026-12-01: Haiku, Unity, Unreal and Steam tasks, without / minimal / with (#34)

Claude Code 2.1.332, `claude-haiku-5-5`, default effort, $2 budget per run, 5 runs per task
and condition, 75 runs. These are the tasks #25 didn't run with `minimal`. `minimal` gives the
agent stub skills with the real names, descriptions and scripts, and a body that only says to
run the script before finishing.

| Task | without skills | minimal skills | with skills |
| --- | --- | --- | --- |
| `steam-linux-depot` | 4/5 solved (96%) | 5/5 solved (100%) | 5/5 solved (100%) |
| `unity-player-build` | 3/5 solved (80%) | 5/5 solved (100%) | 5/5 solved (100%) |
| `unity-release-exceptions` | 0/5 solved (80%) | 0/5 solved (72%) | 0/5 solved (72%) |
| `unity-rename-script` | 5/5 solved (100%) | 5/5 solved (100%) | 5/5 solved (100%) |
| `unreal-gc-crash` | 5/5 solved (100%) | 5/5 solved (100%) | 5/5 solved (100%) |
| **Total** | **17/25** (91%) | **20/25** (94%) | **20/25** (94%) |

- without skills: a skill was loaded in 0/25 runs, a checker script ran in 0/25, cost $0.36
- minimal skills: a skill was loaded in 15/25 runs, a checker script ran in 14/25, cost $0.27
- with skills: a skill was loaded in 13/25 runs, a checker script ran in 13/25, cost $0.27

- **Minimal matched the full skill on every task again.** Skill loads and checker runs were
  about the same in both, so the shorter body didn't make Haiku skip the checker.
- The three failures without skills are the mistakes the checkers report:
  `editor-folder-in-runtime-assembly` (`unity-player-build`, 2 runs) and `ships-debug-symbols`
  (`steam-linux-depot`, 1 run). 3/5 without against 5/5 minimal on `unity-player-build`:
  Fisher's exact test, two-sided, p = 0.44. Over the four scorable tasks, 17/20 against
  20/20: p = 0.23.
- **`unreal-gc-crash` can't tell minimal from with.** No run in any condition ran a checker
  script (9 of 10 runs in the skill conditions loaded no skill), and every run fixed the raw
  pointer from what it already knew.
- **`unity-release-exceptions` measured nothing.** All 15 runs failed the same check, `only
  the broken scripts (or the input setting) changed`. The average check score was 80%
  without skills and 72% with either. Two reasons:
  - **The generator planted two more exceptions by mistake.** The Archer prefab's `Weapon` has
    a projectile but no `muzzle`, so `TryAttack` throws, and the `MainMenu` scene's
    `AudioManager` had no `AudioSource`s assigned. Every run fixed `Weapon.cs` and
    `AudioManager.cs`, which was correct. Both are fixed in `tools/make_find_tasks.py`.
  - **Every run also added defensive null checks and try/catch to 3–10 other scripts.**
    Examples are `Pickup.cs`, `HealthBar.cs`, `InventoryPanel.cs` and `SaveService.cs`. The
    prompt ("fix whatever would throw") invites this, so a rerun on the fixed project would
    probably still fail the check. Whether that check is fair needs deciding first.
- Only 2 of 10 `unity-release-exceptions` runs in the skill conditions loaded `unity-csharp`,
  and only those 2 ran the linter. On 2026-12-01 (#20) it was 1 of 3.
