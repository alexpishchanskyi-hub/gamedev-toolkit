# 2026-12-01: Haiku, Unity, Unreal and Steam tasks, without / minimal / with (#34)

Claude Code 2.1.332, `claude-haiku-5-5`, default effort, $2 budget per run, 5 runs per task
and condition, 75 runs. These are the tasks #25 didn't run with `minimal`. `minimal` gives the
agent stub skills with the real names, descriptions and scripts, and a body that only says to
run the script before finishing.

| Task | without skills | minimal skills | with skills |
| --- | --- | --- | --- |
| `steam-linux-depot` | 4/5 solved (96%) | 5/5 solved (100%) | 5/5 solved (100%) |
| `unity-player-build` | 3/5 solved (80%) | 5/5 solved (100%) | 5/5 solved (100%) |
| `unity-release-exceptions` | 5/5 solved (100%) | 4/5 solved (90%) | 5/5 solved (100%) |
| `unity-rename-script` | 5/5 solved (100%) | 5/5 solved (100%) | 5/5 solved (100%) |
| `unreal-gc-crash` | 5/5 solved (100%) | 5/5 solved (100%) | 5/5 solved (100%) |
| **Total** | **22/25** (95%) | **24/25** (98%) | **25/25** (100%) |

Rescored with `run_evals.py rescore` after two check changes (see below). As first scored,
`unity-release-exceptions` was 0/5 in every condition.

- report only, not counted in solved: `unity-release-exceptions`, "only the broken scripts (or
  the input setting) changed" passed in 0/5 without, 0/5 minimal, 0/5 with

- without skills: a skill was loaded in 0/25 runs, a checker script ran in 0/25, cost $0.36
- minimal skills: a skill was loaded in 15/25 runs, a checker script ran in 14/25, cost $0.27
- with skills: a skill was loaded in 13/25 runs, a checker script ran in 13/25, cost $0.27

- **Minimal matched the full skill on every task but one**, and that one failed run loaded no
  skill. Skill loads and checker runs were about the same in both, so the shorter body didn't
  make Haiku skip the checker.
- The three failures without skills are the mistakes the checkers report:
  `editor-folder-in-runtime-assembly` (`unity-player-build`, 2 runs) and `ships-debug-symbols`
  (`steam-linux-depot`, 1 run). 3/5 without against 5/5 minimal on `unity-player-build`:
  Fisher's exact test, two-sided, p = 0.44. Over the four scorable tasks, 17/20 against
  20/20: p = 0.23.
- **`unreal-gc-crash` can't tell minimal from with.** No run in any condition ran a checker
  script (9 of 10 runs in the skill conditions loaded no skill), and every run fixed the raw
  pointer from what it already knew.
- **`unity-release-exceptions` first scored 0/15, for reasons that had nothing to do with
  the skills.** Every run failed `only the broken scripts (or the input setting) changed`:
  - **The generator planted two more exceptions by mistake.** The Archer prefab's `Weapon` has
    a projectile but no `muzzle`, so `TryAttack` throws, and the `MainMenu` scene's
    `AudioManager` had no `AudioSource`s assigned. Every run fixed `Weapon.cs` and
    `AudioManager.cs`, which was correct. Both are fixed in `tools/make_find_tasks.py`.
  - **Every run also added defensive null checks and try/catch to 3–10 other scripts.**
    Examples are `Pickup.cs`, `HealthBar.cs`, `InventoryPanel.cs` and `SaveService.cs`. The
    prompt ("fix whatever would throw") invites this. The check is now `report_only`: still
    counted (0/15 passed), but no longer part of `solved`.
- **Two `with` runs kept the health bar at the enemy's last known position** once the enemy
  is destroyed. That is correct, but the check only accepted `transform.position = target...`
  on one line. It now accepts the last-known-position fix as well, and a test checks that a
  bar that never moves still fails.
- After both changes, the only failure is `minimal-1`. It loaded no skill and left the legacy
  `Input` call in `PauseMenu.cs`. Only 2 of 10 runs in the skill conditions loaded
  `unity-csharp`, and only those 2 ran the linter, so this task says little about minimal
  against with.
- The rescore compared each run with the project as it was before the generator fix, since
  that's the project the agents started from.
