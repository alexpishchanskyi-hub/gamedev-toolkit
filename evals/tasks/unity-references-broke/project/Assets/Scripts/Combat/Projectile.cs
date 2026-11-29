using UnityEngine;

namespace Ironvale.Combat
{
    [RequireComponent(typeof(Rigidbody))]
    public class Projectile : MonoBehaviour
    {
        [SerializeField] private float speed = 14f;
        [SerializeField] private float lifetime = 3f;

        private int damage;
        private LayerMask targets;

        public void Launch(int amount, LayerMask mask)
        {
            damage = amount;
            targets = mask;
            GetComponent<Rigidbody>().linearVelocity = transform.forward * speed;
            Destroy(gameObject, lifetime);
        }

        private void OnTriggerEnter(Collider other)
        {
            if ((targets.value & (1 << other.gameObject.layer)) == 0) return;
            if (other.TryGetComponent(out Health health)) health.TakeDamage(damage);
            Destroy(gameObject);
        }
    }
}
