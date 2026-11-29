using UnityEngine;
using UnityEngine.UI;
using Ironvale.Combat;

namespace Ironvale.UI
{
    public class HealthBar : MonoBehaviour
    {
        [SerializeField] private Health health;
        [SerializeField] private Image fill;

        private void OnEnable() => health.Changed += OnChanged;
        private void OnDisable() => health.Changed -= OnChanged;

        private void OnChanged(int current, int max) => fill.fillAmount = (float)current / max;
    }
}
