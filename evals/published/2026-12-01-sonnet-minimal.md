# 2026-12-01: Sonnet, 6 tasks, without / minimal / with (#25)

Claude Code 2.1.332, `claude-sonnet-5-5`, default effort, $2 budget per run, 3 runs per task
and condition, 54 runs. `minimal` gives the agent stub skills with the real names, descriptions
and scripts, and a body that only says to run the script before finishing.

| Task | without skills | minimal skills | with skills |
| --- | --- | --- | --- |
| `godot-export-check` | 3/3 solved (100%) | 3/3 solved (100%) | 3/3 solved (100%) |
| `loc-playtest-strings` | 3/3 solved (100%) | 3/3 solved (100%) | 3/3 solved (100%) |
| `loc-polish-counters` | 3/3 solved (100%) | 3/3 solved (100%) | 3/3 solved (100%) |
| `roblox-publish-review` | 3/3 solved (100%) | 3/3 solved (100%) | 3/3 solved (100%) |
| `steam-patch-upload` | 3/3 solved (100%) | 3/3 solved (100%) | 3/3 solved (100%) |
| `steam-upload-prep` | 3/3 solved (100%) | 3/3 solved (100%) | 3/3 solved (100%) |
| **Total** | **18/18** (100%) | **18/18** (100%) | **18/18** (100%) |

- without skills: a skill was loaded in 0/18 runs, a checker script ran in 0/18, cost $2.59
- minimal skills: a skill was loaded in 18/18 runs, a checker script ran in 17/18, cost $2.48
- with skills: a skill was loaded in 18/18 runs, a checker script ran in 18/18, cost $2.79
  - WARNING: commands were refused in 1 run(s); those runs couldn't do everything they tried. Check agent_stdout.txt.

- Sonnet solves every task in every condition, as on 2026-11-29, so these tasks can't tell
  minimal from with. Minimal cost 11% less than with ($2.48 against $2.79).
- The plan's 5-hour usage limit cut off 8 of the 9 `steam-upload-prep` runs in the first pass.
  The runner didn't recognize the limit message then and scored them as failures (one as
  solved), which is now fixed: such runs are void. All 9 `steam-upload-prep` runs were redone
  once the limit allowed, and this table uses those 9 with the other 45 from the first pass.
- The refused command was in `steam-patch-upload/with-1`: a Grep of the checker's source, outside
  the project, which the sandbox refuses. The run solved its task.
- `roblox-publish-review/minimal-3` loaded `roblox-luau`, which has no script, instead of
  `roblox-luau-lint`, so it ran no checker. It found the loop by reading the code.
