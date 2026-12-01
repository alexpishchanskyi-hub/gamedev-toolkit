using UnityEngine;

namespace Ironvale.Combat
{
    public class DamageZone : MonoBehaviour
    {
        [SerializeField] private int damagePerTick = 1;
        [SerializeField] private float tickInterval = 0.5f;

        private float nextTick;

        private void OnTriggerStay(Collider other)
        {
            if (Time.time < nextTick) return;
            if (!other.TryGetComponent(out Health health)) return;
            nextTick = Time.time + tickInterval;
            health.TakeDamage(damagePerTick);
        }
    }
}
