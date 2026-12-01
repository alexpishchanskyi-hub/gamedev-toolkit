# Assembly definition fix recipes

## Fix recipes

**Editor folder inside a runtime asmdef.** Create `<that Editor folder>/<Name>.Editor.asmdef`:

```json
{
    "name": "Game.Gameplay.Editor",
    "references": ["Game.Gameplay"],
    "includePlatforms": ["Editor"],
    "excludePlatforms": [],
    "autoReferenced": true
}
```

If the other asmdefs reference by GUID (`"GUID:..."`), use the runtime asmdef's GUID from
its `.meta` file instead of the name. If you need more Editor folders in the same assembly,
add an `.asmref` (`{"reference": "Game.Gameplay.Editor"}`) to each one.

**`#if` guards.** Only an expression that is true *only* in the editor protects the code:

```csharp
#if UNITY_EDITOR                     // safe
#if UNITY_EDITOR && DEBUG            // safe
#if !UNITY_EDITOR ... #else ...      // the #else branch is safe
#if UNITY_EDITOR || DEVELOPMENT_BUILD // NOT safe: development builds compile it
```

Guard the `using UnityEditor;` line too, not only the code that uses it.

**Cycle.** Find the types each side needs from the other (often just one interface or an
event). Move them into the lower-level assembly, or into a new small `Game.Contracts`
assembly that both reference. Don't merge everything back into one assembly unless the
user agrees: that undoes the compile-time win.

**Editor-only or test reference from runtime code.** The runtime assembly must not need
that code. Move what both need into a runtime assembly, or (if the referencing assembly is
really tooling) make it Editor-only with `"includePlatforms": ["Editor"]`.

## Test assemblies

Use **Create > Testing > Tests Assembly Folder** in Unity, or copy the shape Unity generates:
`nunit.framework.dll` with `overrideReferences: true`, references to `UnityEngine.TestRunner`
and `UnityEditor.TestRunner`, and the define constraint `UNITY_INCLUDE_TESTS`. Test assemblies
are not compiled into player builds.
