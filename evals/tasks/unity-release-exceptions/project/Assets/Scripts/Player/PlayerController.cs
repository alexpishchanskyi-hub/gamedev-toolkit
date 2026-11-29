using UnityEngine;
using UnityEngine.InputSystem;

namespace Ironvale.Player
{
    [RequireComponent(typeof(CharacterController))]
    public class PlayerController : MonoBehaviour
    {
        [SerializeField] private float moveSpeed = 5f;
        [SerializeField] private float turnSpeed = 720f;
        [SerializeField] private Combat.Weapon weapon;
        [SerializeField] private InputActionReference move;
        [SerializeField] private InputActionReference attack;

        private CharacterController controller;

        private void Awake() => controller = GetComponent<CharacterController>();

        private void OnEnable()
        {
            move.action.Enable();
            attack.action.Enable();
        }

        private void OnDisable()
        {
            move.action.Disable();
            attack.action.Disable();
        }

        private void Update()
        {
            Vector2 stick = move.action.ReadValue<Vector2>();
            var input = new Vector3(stick.x, 0f, stick.y);
            if (input.sqrMagnitude > 1f) input.Normalize();
            controller.SimpleMove(input * moveSpeed);
            if (input != Vector3.zero)
            {
                var target = Quaternion.LookRotation(input);
                transform.rotation = Quaternion.RotateTowards(transform.rotation, target, turnSpeed * Time.deltaTime);
            }
            if (attack.action.WasPressedThisFrame() && weapon != null) weapon.TryAttack();
        }
    }
}
