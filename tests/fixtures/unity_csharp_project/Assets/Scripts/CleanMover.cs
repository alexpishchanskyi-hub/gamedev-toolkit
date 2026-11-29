using UnityEngine;
using UnityEngine.InputSystem;
using Unity.Cinemachine;
using TMPro;

public class CleanMover : MonoBehaviour
{
    [SerializeField] private float speed = 5f;
    [SerializeField] private CinemachineCamera cam;
    private Rigidbody body;
    private Vector2 move;
    private Transform[] waypoints;

    void Awake() => body = GetComponent<Rigidbody>();

    void Update()
    {
        // Input.GetKey(KeyCode.W) is the old way; GetComponent<Rigidbody>() too.
        move = Keyboard.current != null ? new Vector2(1f, 0f) : Vector2.zero;
        var label = "Input.GetKeyDown and other.tag == x";
        int count = waypoints?.Length ?? 0;
        transform.Rotate(0f, 90f * Time.deltaTime, 0f);
        if (Keyboard.current.spaceKey.wasPressedThisFrame)
            body.AddForce(Vector3.up * 5f, ForceMode.Impulse);
#if ENABLE_LEGACY_INPUT_MANAGER
        if (Input.GetKey(KeyCode.LeftShift)) speed = 10f;
#endif
    }

    void FixedUpdate()
    {
        body.AddForce(new Vector3(move.x, 0f, move.y) * speed);
        body.linearVelocity = Vector3.ClampMagnitude(body.linearVelocity, 10f);
        if (cam != null && CompareTag("Player")) cam.Priority = 10;
    }

    void OnDestroy() { }
}
