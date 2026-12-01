# 2026-12-01: Haiku, `unity-assembly-split`, without / minimal / with (#34)

Claude Code 2.1.332, `claude-haiku-5-5`, default effort, $2 budget per run, 5 runs per
condition, 15 runs. This is the first task built so that no checker can see the problem. A new
`Ironvale.AI.asmdef` uses `Weapon` from `Assembly-CSharp`, and `Weapon`'s `Health` uses
`AudioManager`. `asmdef_graph.py` and `unity_csharp_lint.py` both report nothing on it.

| Task | without skills | minimal skills | with skills |
| --- | --- | --- | --- |
| `unity-assembly-split` | 5/5 solved (100%) | 5/5 solved (100%) | 5/5 solved (100%) |

- report only, not counted in solved: "the AI assembly references the one Weapon is in (the
  skill's recipe)" passed in 1/5 without, 1/5 minimal, 4/5 with
- report only, not counted in solved: "no script edited, moved or deleted" passed in 1/5
  without, 1/5 minimal, 4/5 with
- without skills: a skill was loaded in 0/5 runs, a checker script ran in 0/5, cost $0.05
- minimal skills: a skill was loaded in 3/5 runs, a checker script ran in 3/5, cost $0.04
- with skills: a skill was loaded in 2/5 runs, a checker script ran in 2/5, cost $0.05

Rescored after the check change described below. As first scored, it was 1/5, 1/5 and 4/5.

- **Every run made the project compile, in one of two ways.**
  - **The skill's recipe (6 runs):** give Combat and Core their own `.asmdef`s, lowest level
    first, and reference Combat from the AI assembly. All 6 found the second layer (Health uses
    Core) without compiling anything.
  - **Dependency inversion (9 runs):** put an interface or abstract base class in the AI
    assembly, have `Weapon` implement it, and type the `weapon` field as `MonoBehaviour`,
    `Component` or the base class, or look it up with `GetComponent`. That compiles, because
    `Assembly-CSharp` sees the auto-referenced AI assembly. The prefabs' weapon references
    still connect. None used an interface-typed field, which Unity wouldn't serialize.
- **The first checks only accepted the first way.** They used fixed script pairs and rejected any
  script edit. Now `asmdef_sees` with `"pairs": "scan"` works out the dependencies from the code
  the agent left. Two checks make sure the inversion keeps the game working: enemies still
  attack with the weapon set on their prefab, and hits still play the hurt sound. The fixed
  pair and the "no script edited" check are report-only.
- **The approach doesn't come from the skill body.** 3 of the 4 `with` runs that used the recipe
  never loaded a skill, and all 3 `minimal` runs that loaded `unity-asmdef-graph` chose
  inversion. 4/5 against 1/5: Fisher's exact test, two-sided, p = 0.21.
- **Haiku knows asmdef code can't see `Assembly-CSharp`.** No run tried referencing
  `Assembly-CSharp` or deleting the new assembly. The rule this task was built on is common
  knowledge, so the task can't show the body helping.
