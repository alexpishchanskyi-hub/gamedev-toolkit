---
name: unity-csharp
description: Writes Unity C# that fits the project's actual Unity version, input settings and packages, and lints existing scripts for the mistakes AI agents and old tutorials make - Unity 6 renames (Rigidbody.velocity to linearVelocity, PhysicMaterial to PhysicsMaterial, FindObjectOfType), Unity 6 API in older projects, legacy Input calls when only the Input System is enabled, Cinemachine 2 vs 3 namespaces, missing packages, `?.` and `??` on Unity objects, `new` on MonoBehaviours, class/file name mismatches, and GetComponent, Find or physics in Update. Covers lifecycle order, serialization, the Input System, Rigidbody movement, ScriptableObjects, coroutines vs Awaitable and editor-only code. Use whenever writing or reviewing Unity C# (MonoBehaviour, ScriptableObject, editor scripts), when Unity reports CS0618 obsolete warnings, CS0246/CS0234 missing type or namespace errors, InvalidOperationException from UnityEngine.Input, "Missing script", or when code works in one Unity version but not another.
license: MIT
compatibility: Python 3.10+, standard library only. Unity itself is not required. Rules cover Unity 2021.3 LTS through Unity 6.
metadata:
  author: gamedev-toolkit
  version: "0.1.0"
---

# Unity C#

Unity changed a lot between 2021 and Unity 6, and most C# online targets older versions.
**Before writing code, find out what this project is:**

| Read | Tells you |
| --- | --- |
| `ProjectSettings/ProjectVersion.txt` (`m_EditorVersion`) | `6000.x` = Unity 6, `2022.3` / `2021.3` = older LTS. Decides the API names below |
| `ProjectSettings/ProjectSettings.asset` (`activeInputHandler`) | `0` = old Input Manager, `1` = Input System only, `2` = both |
| `Packages/manifest.json` and `packages-lock.json` | Which packages (and major versions) exist: Input System, Cinemachine 2 or 3, URP/HDRP, TextMeshPro |
| Existing scripts | Namespace and naming style, `[SerializeField] private` vs public fields, assembly layout |

Then write code for that version, and run the linter on what you wrote.

## Run the linter

`${CLAUDE_SKILL_DIR}` is this skill's folder, where its scripts are. Run the commands from the
project folder as shown, without searching for the script. If the variable was not filled
in, use the base directory shown when the skill loaded.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/unity_csharp_lint.py" path/to/UnityProject             # whole project
python "${CLAUDE_SKILL_DIR}/scripts/unity_csharp_lint.py" . --only Assets/Scripts/Player.cs  # just the files you changed
python "${CLAUDE_SKILL_DIR}/scripts/unity_csharp_lint.py" . --json
```

`Assets/Plugins/` (usually third-party code) is skipped unless you pass `--include-plugins`.
Exit code `0` = no errors, `1` = errors, `2` = not a Unity project. Code inside
`#if UNITY_6000_0_OR_NEWER`-style version guards and `#if ENABLE_LEGACY_INPUT_MANAGER` is
treated as deliberate and not reported.

| Code | Severity | Meaning and fix |
| --- | --- | --- |
| `legacy-input` | error | `Input.GetKey` & co. while Active Input Handling is *Input System Package (New)*: throws `InvalidOperationException` at runtime. Rewrite with the Input System (below), or ask the user to switch to *Both* |
| `api-too-new` | error | Unity 6 / 2023 API in an older project (`linearVelocity`, `PhysicsMaterial`, `Awaitable`, `destroyCancellationToken`, `FindFirstObjectByType` before 2021.3). Doesn't compile. Use the old name from the table below |
| `missing-package` | error / warning | `using` a namespace whose package isn't installed (CS0246/CS0234). Warning when there's no `packages-lock.json` to rule out an indirect dependency. Ask before adding packages |
| `package-version` | error | Namespace from the wrong major version, mainly `using Cinemachine;` with Cinemachine 3 or `using Unity.Cinemachine;` with 2.x |
| `new-monobehaviour` | error | `new SomeComponent()`: Unity logs a warning and the object never works. `AddComponent<T>()` or `Instantiate(prefab)` |
| `removed-api` | error | `GUIText` / `GUITexture` (removed in 2019.3) |
| `unity6-rename` | warning | `Rigidbody(2D).velocity / drag / angularDrag` in Unity 6: obsolete, use `linearVelocity / linearDamping / angularDamping` |
| `obsolete-api` | warning | `FindObjectOfType` (2023.1+), `PhysicMaterial` (Unity 6), `WWW`, `Application.LoadLevel`, `OnLevelWasLoaded` |
| `unity-null-check` | warning | `?.`, `??`, `??=` or `is null` on a `UnityEngine.Object`. Explained below |
| `class-file-name` | warning | A MonoBehaviour/ScriptableObject in a file with no class of the same name: can't be added in the Inspector or saved in scenes/prefabs |
| `new-scriptableobject` | warning | `new MyData()` on a ScriptableObject. `ScriptableObject.CreateInstance<MyData>()` |
| `get-component-per-frame` | warning | `GetComponent` in `Update`/`LateUpdate`/`FixedUpdate`. Cache it in `Awake` |
| `find-per-frame` | warning | `GameObject.Find*` / `Find*ObjectByType` every frame. Find once, or use a serialized reference |
| `physics-in-update` | warning | `AddForce` / `MovePosition` in `Update`. Move to `FixedUpdate` (one-shot `ForceMode.Impulse` is fine) |
| `frame-dependent-movement` | warning | `transform.Translate/Rotate/position +=` in `Update` with no `Time.deltaTime` anywhere in the method |
| `tag-compare` | warning | `obj.tag == "X"` allocates. `CompareTag("X")` |
| `alloc-per-frame` | info | `new List<>`, `ToList()`, `Physics.RaycastAll` etc. every frame. Reuse buffers |
| `empty-unity-message` | info | Empty `Update`/`LateUpdate`/`FixedUpdate`/`OnGUI`: still called every frame. Delete it |
| `string-method-name` | info | `SendMessage("X")`, `Invoke("X")`, `StartCoroutine("X")`: breaks silently on rename |

Present errors first, with file and line. Fix errors and warnings in code you wrote; for
existing code, list them and ask before changing files the user didn't mention. Unity's
own Roslyn analyzers (`Microsoft.Unity.Analyzers`, bundled with the Visual Studio / Rider
Unity tooling) catch more type-level problems inside the IDE.

## Version table

| Older Unity | Unity 6 (6000.x) | Notes |
| --- | --- | --- |
| `rb.velocity` | `rb.linearVelocity` | Rigidbody and Rigidbody2D. Old name obsolete |
| `rb.drag` / `rb.angularDrag` | `rb.linearDamping` / `rb.angularDamping` | Same |
| `PhysicMaterial` | `PhysicsMaterial` | 3D only; `PhysicsMaterial2D` is unchanged |
| `FindObjectOfType<T>()` | `FindFirstObjectByType<T>()` / `FindAnyObjectByType<T>()` | New names since 2023.1 (also late 2021.3 / 2022.2 patches). `Any` is faster when you don't care which |
| `FindObjectsOfType<T>()` | `FindObjectsByType<T>(FindObjectsSortMode.None)` | Sorting costs time; ask for it only if needed |
| Coroutines only | `Awaitable` (2023.1+) | `await Awaitable.NextFrameAsync()`, `WaitForSecondsAsync(t)`, `FixedUpdateAsync()` |
| Manual `CancellationTokenSource` | `destroyCancellationToken` (2022.2+) | Cancelled when the MonoBehaviour is destroyed |
| `com.unity.textmeshpro` | Part of `com.unity.ugui` 2.0 | Still `using TMPro;` |
| Cinemachine 2: `using Cinemachine;`, `CinemachineVirtualCamera`, `CinemachineFreeLook` | Cinemachine 3: `using Unity.Cinemachine;`, `CinemachineCamera` + `CinemachineFollow` / `CinemachineOrbitalFollow` / `CinemachineRotationComposer` | Decided by the **package** version, not the Unity version |

Never write the Unity 6 column into a 2022.3 project or the old column into Unity 6 code.
If code must support both, guard it: `#if UNITY_6000_0_OR_NEWER ... #else ... #endif`.

## Rules

1. **Serialized private fields**: `[SerializeField] private float speed = 5f;`, not public
   fields. Unity serializes public and `[SerializeField]` fields of serializable types; it
   does **not** serialize properties (use `[field: SerializeField] public int Hp { get; private set; }`),
   static fields, `Dictionary`, or interface-typed fields (use `[SerializeReference]` for those).
2. **Renaming a serialized field loses its Inspector values** in every scene and prefab.
   Keep them with `[FormerlySerializedAs("oldName")]` (`UnityEngine.Serialization`).
3. **Lifecycle**: `Awake` (own setup, cache components) → `OnEnable` (subscribe to events) →
   `Start` (talk to other objects, which are now awake) → `FixedUpdate` (physics) → `Update`
   (input, game logic) → `LateUpdate` (cameras, follow) → `OnDisable` (unsubscribe) → `OnDestroy`.
   Every `+=` in `OnEnable` needs a `-=` in `OnDisable`.
4. **Cache components**: `GetComponent` in `Awake`, or `[SerializeField]` and assign in the
   Inspector. Use `TryGetComponent(out T c)` when a component may be missing. `Camera.main`
   is cached by Unity since 2020.2, so it's fine to call.
5. **Unity objects and null.** `UnityEngine.Object` overrides `==`: a destroyed object (and
   a missing component returned by `GetComponent` in the Editor) compares `== null` but is
   not a real C# null. `?.`, `??`, `??=` and `is null` skip that override, so they treat a
   destroyed object as alive and then throw `MissingReferenceException`. Write
   `if (target != null) target.DoThing();` or `if (target)`. `GetComponent<T>() ?? AddComponent<T>()`
   is a classic bug; write `if (!TryGetComponent(out T c)) c = gameObject.AddComponent<T>();`.
   Plain C# objects (your own classes, arrays, `List<T>`) can use `?.` normally.
6. **Never `new` a MonoBehaviour**: `AddComponent<T>()` or `Instantiate(prefab)`.
   ScriptableObjects: `ScriptableObject.CreateInstance<T>()` or an asset made via `[CreateAssetMenu]`.
7. **One MonoBehaviour per file, file named after the class.** Moving or renaming the file
   means moving its `.meta` too (see `unity-project-hygiene`).
8. **Physics in `FixedUpdate`**, input in `Update`. Move rigidbodies with forces, velocity or
   `MovePosition`, not by setting `transform.position` (that teleports and skips collisions).
   Turn on Rigidbody interpolation for anything the camera follows.
9. **Frame-rate independence**: multiply per-frame changes by `Time.deltaTime`. For smoothing
   use `Vector3.Lerp(a, b, 1f - Mathf.Exp(-sharpness * Time.deltaTime))`, not `Lerp(a, b, 0.1f)`.
10. **No per-frame allocations** in hot code: no LINQ, string concatenation, `new List<>`,
    or `GetComponents` without a buffer in `Update`. Use `CompareTag`, not `tag ==`.
11. **Editor-only code** (`using UnityEditor;`) goes in an `Editor` folder / Editor asmdef or
    inside `#if UNITY_EDITOR`. The `unity-asmdef-graph` skill checks this.
12. **Static state survives Play mode when Domain Reload is off** (Enter Play Mode Options).
    Reset statics in a `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]` method.

## Input System

When `activeInputHandler` is `1` (Unity 6 projects default to the Input System), the old
`Input` class throws. Quick polling:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

var kb = Keyboard.current;                      // null if no keyboard is connected
if (kb != null && kb.spaceKey.wasPressedThisFrame) Jump();
Vector2 mouse = Mouse.current.position.ReadValue();
```

For gameplay, use actions so rebinding and gamepads work. Reference them from the asset
instead of hard-coding keys:

```csharp
[SerializeField] private InputActionReference move;   // drag Player/Move here
[SerializeField] private InputActionReference jump;

void OnEnable()  { move.action.Enable(); jump.action.Enable(); jump.action.performed += OnJump; }
void OnDisable() { jump.action.performed -= OnJump; }
void OnJump(InputAction.CallbackContext ctx) => jumpQueued = true;
void Update()    { input = move.action.ReadValue<Vector2>(); }
```

Input System 1.8+ also has project-wide actions: `InputSystem.actions.FindAction("Move")`
(Unity 6 templates ship `InputSystem_Actions.inputactions` with Move/Look/Jump/Attack).
Old → new: `GetAxis("Horizontal")` → a Vector2 action; `GetKeyDown(KeyCode.Space)` →
`Keyboard.current.spaceKey.wasPressedThisFrame`; `GetMouseButtonDown(0)` →
`Mouse.current.leftButton.wasPressedThisFrame`; `Input.mousePosition` →
`Mouse.current.position.ReadValue()`.

## Movement templates

```csharp
// Rigidbody character (3D). Unity 6 names; use velocity in older versions.
[RequireComponent(typeof(Rigidbody))]
public class PlayerMover : MonoBehaviour
{
    [SerializeField] private InputActionReference move;
    [SerializeField] private float speed = 6f;
    private Rigidbody body;
    private Vector2 input;

    void Awake() => body = GetComponent<Rigidbody>();
    void OnEnable() => move.action.Enable();
    void Update() => input = move.action.ReadValue<Vector2>();

    void FixedUpdate()
    {
        Vector3 target = new Vector3(input.x, 0f, input.y) * speed;
        Vector3 v = body.linearVelocity;
        body.linearVelocity = new Vector3(target.x, v.y, target.z);   // keep gravity on Y
    }
}
```

```csharp
// CharacterController: no physics forces, you apply gravity yourself.
[SerializeField] private float speed = 6f, gravity = -20f;
private CharacterController controller;
private float verticalVelocity;

void Awake() => controller = GetComponent<CharacterController>();

void Update()
{
    if (controller.isGrounded && verticalVelocity < 0f) verticalVelocity = -2f;
    verticalVelocity += gravity * Time.deltaTime;
    Vector3 motion = new Vector3(input.x, 0f, input.y) * speed + Vector3.up * verticalVelocity;
    controller.Move(motion * Time.deltaTime);   // call Move once per frame
}
```

## Data, events and async

- **ScriptableObjects for shared data** (weapon stats, enemy configs):
  `[CreateAssetMenu(menuName = "Game/Weapon")] public class WeaponData : ScriptableObject { ... }`.
  Changes made to them in Play mode **persist** in the Editor (not in builds). Don't store
  runtime state in them unless you reset it.
- **Events**: C# `event Action<int> Damaged;` for code-to-code; `UnityEvent` when designers
  wire responses in the Inspector. Avoid `SendMessage`.
- **Coroutines** stop when the GameObject is deactivated or destroyed. Cache
  `new WaitForSeconds(t)` if one runs in a loop.
- **Awaitable (2023.1+)**: don't await the same `Awaitable` twice (instances are pooled).
  Pass `destroyCancellationToken` so work stops when the object dies:
  `await Awaitable.WaitForSecondsAsync(1f, destroyCancellationToken);`. In `async void`
  methods, wrap the body in try/catch and ignore `OperationCanceledException`.
- Unity API is main-thread only. After `await Awaitable.BackgroundThreadAsync()`, come back
  with `await Awaitable.MainThreadAsync()` before touching GameObjects.

## After writing code

1. Run `python "${CLAUDE_SKILL_DIR}/scripts/unity_csharp_lint.py" . --only <files you changed>` and fix what it reports.
2. If Unity is installed and the editor is closed, the `unity-batchmode` skill's compile check
   (`-batchmode -nographics -quit`, then search the log for `error CS`) proves it compiles.
   If a Unity MCP server is connected, ask it to refresh assets and read the console instead.
3. New scripts get `.meta` files the next time Unity focuses. Remind the user to commit them.
