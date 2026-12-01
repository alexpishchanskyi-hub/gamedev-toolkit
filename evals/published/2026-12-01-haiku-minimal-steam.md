# 2026-12-01: Haiku, Steam tasks, without / minimal / with (#25)

Claude Code 2.1.332, `claude-haiku-5-5`, default effort, $2 budget per run, 10 runs per task
and condition, 60 runs. `minimal` gives the agent stub skills with the real names, descriptions
and scripts, and a body that only says to run the script before finishing.

| Task | without skills | minimal skills | with skills |
| --- | --- | --- | --- |
| `steam-patch-upload` | 7/10 solved (94%) | 10/10 solved (100%) | 10/10 solved (100%) |
| `steam-upload-prep` | 0/10 solved (72%) | 10/10 solved (100%) | 10/10 solved (100%) |
| **Total** | **7/20** (83%) | **20/20** (100%) | **20/20** (100%) |

- without skills: a skill was loaded in 0/20 runs, a checker script ran in 0/20, cost $0.16
- minimal skills: a skill was loaded in 20/20 runs, a checker script ran in 20/20, cost $0.13
- with skills: a skill was loaded in 20/20 runs, a checker script ran in 20/20, cost $0.13

Fisher's exact test, two-sided: minimal vs without p = 1.3e-5 for both tasks together,
1.1e-5 for `steam-upload-prep`, 0.21 for `steam-patch-upload`. Minimal vs with: identical.

- Without the skill, all 10 `steam-upload-prep` runs left `SetLive "default"` in the app build
  (`setlive-default`; one also shipped `steam_appid.txt`), and 3 of 10 `steam-patch-upload`
  runs shipped junk (`ships-junk`). That's 7/20, against 4/20 in the 2026-12-01 rerun.
- With the stub, every run loaded `steam-release-checklist`, ran `steam_check.py --help`, then
  ran the checker and fixed what it reported. That's one more checker call per run than with
  the full skill (86 against 65), at the same cost.
- In every run of both skill conditions, the first `python` call failed because this machine
  only has the `py` launcher, and the agent switched to `py -3`. Each run had the same
  problem, so it doesn't change the comparison.
