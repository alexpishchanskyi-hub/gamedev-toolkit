---
name: unreal-project-hygiene
description: Use when an Unreal Engine 5 project crashes at random or after a while (often a UObject pointer the garbage collector freed), fails to open or compile, reports "modules are missing or built with a different engine version", or before committing or auditing an Unreal repo. Checks the project folder without the editor - .uproject and .uplugin JSON, modules missing their Build.cs, missing Editor/Game Target.cs, headers where .generated.h is not the last include or GENERATED_BODY is missing, raw UObject pointers without UPROPERTY, and Git setup (.gitignore, LFS for .uasset/.umap, tracked Binaries/Intermediate).
license: MIT
compatibility: Python 3.10+, standard library only. Unreal itself is not required. Optional git for tracked-file checks.
metadata:
  author: gamedev-toolkit
  version: "0.1.0"
---

# Unreal project hygiene

## Run

`${CLAUDE_SKILL_DIR}` is this skill's folder, where its scripts are. Run the commands from the
project folder as shown, without searching for the script. If the variable was not filled
in, use the base directory shown when the skill loaded.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/ue_project_check.py" path/to/ProjectFolder        # folder containing the .uproject
python "${CLAUDE_SKILL_DIR}/scripts/ue_project_check.py" . --json
python "${CLAUDE_SKILL_DIR}/scripts/ue_project_check.py" . --format github           # PR annotations in CI
```

Exit code `0` = no errors, `1` = errors, `2` = no `.uproject` found.

## Fixes the messages leave out

| Code | Fix |
| --- | --- |
| `uproject-json`, `uplugin-json` | Fix the JSON (usually a trailing comma after hand edits) |
| `module-missing` | Remove the module from `.uproject` or create `Source/<Name>/<Name>.Build.cs` |
| `no-editor-target` / `no-game-target` | Add `Source/<Project>Editor.Target.cs` (`Type = TargetType.Editor`) / `Source/<Project>.Target.cs` (`Type = TargetType.Game`) |
| `missing-generated-include` / `missing-generated-body` | Add the include as the last `#include` / `GENERATED_BODY()` as the first line of the class or struct body |
| `raw-uobject-member` | A heuristic: check the member before changing it |
| `no-lfs`, `no-gitignore`, `gitignore-incomplete` | Run the `game-repo-setup` skill with `--engine unreal` |
| `generated-tracked` | `git rm -r --cached Binaries Intermediate Saved DerivedDataCache` |
| `plugin-unbuilt` | Fine for programmers. Artists without Visual Studio need prebuilt plugin Binaries |

Ask before deleting folders, even generated ones, if the user has uncommitted work there
(for example a `Saved/` folder holding their only autosaves).

## Reference

- [references/modules-missing.md](references/modules-missing.md): rebuilding when the editor
  says "Modules are missing or built with a different engine version". Read it when the
  editor won't open the project.
