# Evals: do the skills actually help?

Each task is a small, realistic broken game project plus the kind of request a developer
would type. The runner gives an agent the same request twice: **without** the toolkit and
**with** the task's plugin. It then scores both results with the toolkit's own checkers and
plain file checks. The difference between the two columns is what the skills are worth.

## Tasks

| Task | Plugin | What a correct fix needs |
| --- | --- | --- |
| `godot-port-player` | godot | Godot 3 → 4 syntax and API, without redeclaring the built-in `velocity` |
| `godot-texture-case` | godot | Fix the letter-case of a `res://` path, not rename the file another script preloads |
| `unity-player-build` | unity | Get editor code out of the player build (Editor asmdef, `#if UNITY_EDITOR`), keep the tools |
| `unity-rename-script` | unity | Rename a MonoBehaviour **and its .meta**, keeping the GUID prefabs reference |
| `unreal-dangling-pointer` | unreal | `UPROPERTY()` on a raw `AActor*` member the garbage collector can free |
| `unreal-repo-setup` | core, unreal | `.gitignore` for generated folders, `.uasset`/`.umap` in Git LFS, content not ignored |
| `loc-fix-german` | core | Fix renamed placeholders, a `%d`/`%s` swap and an unquoted comma, English untouched |
| `loc-add-key` | core | Translate a hard-coded label in all three languages, every `tr()` key in the table |
| `steam-upload-prep` | core | No `SetLive "default"`, exclude `steam_appid.txt` and `.pdb`, `Recursive`, build folder untouched |
| `roblox-hud-placement` | roblox | Move a LocalScript out of ReplicatedStorage into the client scripts folder |
| `roblox-shop-remote` | roblox | A RemoteEvent shop where only the server checks and deducts coins |
| `roblox-modernize` | roblox | Replace `wait`/`spawn`/`delay`, `BodyVelocity`, `Humanoid:LoadAnimation`, `FindPartOnRay` |

Prompts never mention the skills, linters or this repo. Each task's checks are in its
`task.json`.

## Results

**Pilot, 2026-11-29: Claude Code 2.1.316, Sonnet, 1 run per task and condition.** This is
not yet a published result (that needs 3+ runs per task), but it's clear enough to report:

| | Without skills | With skills |
| --- | --- | --- |
| Tasks solved | 12/12 | 12/12 |
| Runs that loaded a skill | 0/12 | 8/12 |
| Runs that ran a checker script | 0/12 | 7/12 |
| Cost (12 runs) | $0.83 | $0.86 |

- **These tasks are too easy for Sonnet to show a difference.** Each prompt names the
  problem or the file, and the problems are well known, so the model fixes them from what it
  already knows.
- **The skills were really used, and cost almost nothing extra.** For example, in
  `unity-player-build` the agent loaded `unity-asmdef-graph` and ran `asmdef_graph.py` before
  and after its fix.
- **Next:** harder tasks where the agent has to *find* the problem (for example "check this
  project before export", with one bad path among many files), and runs with a smaller model.

An earlier pilot the same day was void. The runner left the Skill tool out of `--tools`, so
"with skills" agents couldn't load the skills, and it refused chained shell commands. Both
are fixed, and the summary now warns about refused commands.

## Running

```bash
python evals/run_evals.py list
python evals/run_evals.py check                         # free: verifies every task's scoring
python evals/run_evals.py run --model sonnet --runs 3   # both conditions, all tasks
python evals/run_evals.py run --tasks roblox-shop-remote --conditions with --runs 1
```

`run` uses the `claude` CLI, which must be signed in (run `claude` once and log in) or have
`ANTHROPIC_API_KEY` set. **It spends tokens.** Each agent run is capped with `--budget`
(default $2), so the worst case is tasks × conditions × runs × budget. Typical runs cost far
less. Use `--jobs 4` to run in parallel.

Results go to `evals/results/<timestamp>/` (git-ignored):

- `summary.md` / `summary.json`: solved count and average check score per task and condition, plus cost
- `<task>/<condition>-<n>/`: the agent's final project, its output (`agent_stdout.txt`) and `result.json` with every check

### Isolation

The agent runs headless (`claude -p`) in a fresh copy of the project in the system temp
folder, outside this repo, so it can't find the toolkit's skills on disk. The runner passes:

- `--restricted`: your user and project settings files are ignored, file tools are confined
  to the project folder, and only the tools named below are available;
- `--strict-mcp-config`: no MCP servers (a connected Roblox Studio or Blender stays out of it);
- `--tools Read,Edit,Write,Glob,Grep,Bash,Skill`. `Skill` is what loads a plugin's skills;
  without it the agent sees the skills listed but can't open them;
- `--allowedTools Bash`: any shell command. Agents chain commands (`cd dir && mv a b`), which
  narrower per-command rules refuse, and the skills' checkers are Python scripts anyway;
- `--plugin-dir plugins/<name>` only in the **with** condition;
- `--no-session-persistence` and `--max-budget-usd`.

The agent can run any shell command, starting in that folder. Only run agents you trust, or
run the evals in a container or VM.

Each run records, from Claude Code's stream-json output, which skills the agent loaded, how
many checker scripts it ran and how many commands were refused. The summary shows how often
the skills were used, and warns when refused commands crippled a run.

### Other agents

```bash
python evals/run_evals.py run --agent-cmd '["my-agent", "exec", "{prompt}"]' --skills-into .agents/skills
```

`{prompt}` is replaced with the task prompt. `{plugin_dirs}` expands to the plugin folders in
the "with" condition, or to nothing in the "without" condition. `--skills-into` copies the
skill folders into the project instead, for agents that read project-level skills.

## Adding a task

```
evals/tasks/<id>/
  task.json      # id (= folder name), title, plugins, prompt, checks, optional solution_delete
  project/       # the starting project, as small as possible
  solution/      # files that overwrite project/ to make a known-good fix
```

| Check `type` | Passes when |
| --- | --- |
| `no_findings` | A checker (`tool`: `godot`, `unity`, `asmdef`, `unreal`, `loc`, `steam`, `luau`) reports no error, or nothing matching `codes`, optionally only for `file` |
| `contains` / `not_contains` | Every / no regex in `patterns` matches `file` (or any file matching `glob`) |
| `glob_contains` | At least one file matching `glob` contains all `patterns` |
| `exists` / `missing` | All `files` exist / don't exist |
| `unchanged` | All `files` are byte-identical to the starting project |
| `meta_guid` | `file`'s Unity `.meta` has `guid` |
| `csv_column_unchanged` | A CSV `column` keeps its values (rows that were malformed at the start are skipped) |

Then run `python evals/run_evals.py check`: the starting project must fail and the solution
must pass. Add plausible **wrong** fixes to `tests/test_evals.py` when a check exists to catch
them. Keep prompts free of hints about the skills.

## Caveats

- Twelve tasks is a small sample, and the scoring is text patterns and static checks, not a
  running engine. A creative correct fix can fail a pattern; check `result.json` before trusting
  a surprising number.
- Agents are non-deterministic: use `--runs 3` or more and report solved counts, not single
  runs.
- The tasks were written by the toolkit's authors around problems the skills cover, so they
  measure whether the skills do their job, not how often these problems occur in real projects.
