# Data, events and async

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
