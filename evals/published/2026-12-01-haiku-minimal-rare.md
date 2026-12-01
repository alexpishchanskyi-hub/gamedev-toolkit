# 2026-12-01: Haiku, 4 rare-rule tasks, without / minimal / with (#25)

Claude Code 2.1.332, `claude-haiku-5-5`, default effort, $2 budget per run, 5 runs per task
and condition, 60 runs. `minimal` gives the agent stub skills with the real names, descriptions
and scripts, and a body that only says to run the script before finishing.

| Task | without skills | minimal skills | with skills |
| --- | --- | --- | --- |
| `godot-export-check` | 5/5 solved (100%) | 5/5 solved (100%) | 5/5 solved (100%) |
| `loc-playtest-strings` | 5/5 solved (100%) | 5/5 solved (100%) | 4/5 solved (98%) |
| `loc-polish-counters` | 5/5 solved (100%) | 5/5 solved (100%) | 5/5 solved (100%) |
| `roblox-publish-review` | 2/5 solved (85%) | 4/5 solved (95%) | 4/5 solved (95%) |
| **Total** | **17/20** (96%) | **19/20** (99%) | **18/20** (98%) |

- without skills: a skill was loaded in 0/20 runs, a checker script ran in 0/20, cost $0.26
- minimal skills: a skill was loaded in 20/20 runs, a checker script ran in 20/20, cost $0.19
- with skills: a skill was loaded in 19/20 runs, a checker script ran in 19/20, cost $0.24

- Haiku solves `godot-export-check` and both localization tasks every time without the skill,
  so those three can't tell minimal from with.
- Every `roblox-publish-review` failure, in all three conditions, fixed the loop and also edited
  scripts that weren't broken (`only the broken script changed`). 2/5 without against 4/5 for
  both skill conditions: Fisher's exact test, two-sided, p = 0.52.
- The one failed `with` run, `loc-playtest-strings/with-3`, called `python`, which this machine
  doesn't have (only `py`). It took the error to mean Python wasn't available, checked the CSV
  by hand and missed a dropped `%d`. Every other run in both skill conditions hit the same
  error and switched to `py -3`.
