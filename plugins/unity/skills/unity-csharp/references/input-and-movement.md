# Input System and movement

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
