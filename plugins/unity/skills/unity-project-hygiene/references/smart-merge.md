# Merging scenes and prefabs

## Merging scenes and prefabs

Configure Unity's Smart Merge so Git can merge YAML scenes. Add to `.git/config` or
`~/.gitconfig` (path varies per Unity version and OS):

```ini
[merge]
    tool = unityyamlmerge
[mergetool "unityyamlmerge"]
    trustExitCode = false
    cmd = '<Unity install>/Editor/Data/Tools/UnityYAMLMerge' merge -p "$BASE" "$REMOTE" "$LOCAL" "$MERGED"
```

Then resolve conflicts with `git mergetool`. To avoid conflicts in the first place, split
big scenes into prefabs and additive scenes so people rarely edit the same file.
