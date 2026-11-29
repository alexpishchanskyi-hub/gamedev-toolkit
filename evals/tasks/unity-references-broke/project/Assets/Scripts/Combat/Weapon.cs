using UnityEngine;

namespace Ironvale.Combat
{
    public class Weapon : MonoBehaviour
    {
        [SerializeField] private int damage = 2;
        [SerializeField] private float cooldown = 0.6f;
        [SerializeField] private float range = 1.5f;
        [SerializeField] private Projectile projectilePrefab;
        [SerializeField] private Transform muzzle;
        [SerializeField] private LayerMask targets;

        private float nextAttack;

        public float Range => projectilePrefab != null ? 12f : range;

        public bool TryAttack()
        {
            if (Time.time < nextAttack) return false;
            nextAttack = Time.time + cooldown;
            if (projectilePrefab != null)
            {
                var p = Instantiate(projectilePrefab, muzzle.position, muzzle.rotation);
                p.Launch(damage, targets);
                return true;
            }
            foreach (var hit in Physics.OverlapSphere(transform.position + transform.forward * range * 0.5f, range * 0.5f, targets))
            {
                if (hit.TryGetComponent(out Health health)) health.TakeDamage(damage);
            }
            return true;
        }
    }
}
