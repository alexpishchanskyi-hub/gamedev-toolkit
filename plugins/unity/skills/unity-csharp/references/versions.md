# Unity versions: old and new API names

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
