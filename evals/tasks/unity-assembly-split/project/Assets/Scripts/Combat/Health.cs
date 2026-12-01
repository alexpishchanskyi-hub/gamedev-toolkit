using UnityEngine;
using UnityEngine.Events;
using Ironvale.Core;

namespace Ironvale.Combat
{
    public class Health : MonoBehaviour
    {
        [SerializeField] private int maxHealth = 10;
        [SerializeField] private UnityEvent onDeath = new UnityEvent();
        [SerializeField] private AudioClip hurtSound;

        public int Current { get; private set; }
        public int Max => maxHealth;
        public event System.Action<int, int> Changed;

        private void Awake() => Current = maxHealth;

        public void TakeDamage(int amount)
        {
            if (Current <= 0) return;
            Current = Mathf.Max(Current - amount, 0);
            Changed?.Invoke(Current, maxHealth);
            if (AudioManager.Instance != null) AudioManager.Instance.PlaySfx(hurtSound);
            if (Current == 0) onDeath.Invoke();
        }

        public void Heal(int amount)
        {
            Current = Mathf.Min(Current + amount, maxHealth);
            Changed?.Invoke(Current, maxHealth);
        }
    }
}
