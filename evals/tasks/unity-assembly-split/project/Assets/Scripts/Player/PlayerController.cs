using UnityEngine;

namespace Ironvale.Player
{
    [RequireComponent(typeof(CharacterController))]
    public class PlayerController : MonoBehaviour
    {
        [SerializeField] private float moveSpeed = 5f;
        [SerializeField] private float turnSpeed = 720f;
        [SerializeField] private Combat.Weapon weapon;

        private CharacterController controller;

        private void Awake() => controller = GetComponent<CharacterController>();

        private void Update()
        {
            var input = new Vector3(Input.GetAxisRaw("Horizontal"), 0f, Input.GetAxisRaw("Vertical"));
            if (input.sqrMagnitude > 1f) input.Normalize();
            controller.SimpleMove(input * moveSpeed);
            if (input != Vector3.zero)
            {
                var target = Quaternion.LookRotation(input);
                transform.rotation = Quaternion.RotateTowards(transform.rotation, target, turnSpeed * Time.deltaTime);
            }
            if (Input.GetButtonDown("Fire1") && weapon != null) weapon.TryAttack();
        }
    }
}
