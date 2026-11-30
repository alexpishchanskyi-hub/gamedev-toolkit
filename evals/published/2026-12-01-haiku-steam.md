Claude Code haiku, 10 run(s) per task, 20261130-232510

| Task | without skills | with skills |
| --- | --- | --- |
| `steam-patch-upload` | 4/10 solved (88%) | 10/10 solved (100%) |
| `steam-upload-prep` | 0/10 solved (75%) | 10/10 solved (100%) |
| **Total** | **4/20** (82%) | **20/20** (100%) |

- without skills: a skill was loaded in 0/20 runs, a checker script ran in 0/20, cost $0.16
- with skills: a skill was loaded in 20/20 runs, a checker script ran in 18/20, cost $0.13
  - WARNING: commands were refused in 1 run(s); those runs couldn't do everything they tried. Check agent_stdout.txt.

Claude Code 2.1.332, `claude-haiku-5-5`, default effort, $2 budget per run. Rerun for #29 to
check the 2026-11-29 result (1/6 without, 5/6 with). Fisher's exact test, two-sided:
p = 1.5e-7 for both tasks together, 1.1e-5 for `steam-upload-prep`, 0.011 for `steam-patch-upload`.

- Without the skill, all 10 `steam-upload-prep` runs left `SetLive "default"` in the app build
  (`setlive-default`), and 6 of 10 `steam-patch-upload` runs shipped junk (`ships-junk`).
- With the skill, every run loaded `steam-release-checklist`. 18 of 20 ran `steam_check.py`.
  The two that didn't still solved their task. The refused command was in
  `steam-upload-prep/with-7`: a Glob of the skill folder to find the script (#19).
- Since 2026-11-29, `steam-release-checklist` gained the `depots-share-files` check and one
  clause in its description. Neither task depends on it. Rescoring the 2026-11-29 run with
  today's checks gives the same 1/6 and 5/6.
