using UnityEngine;
using UnityEngine.UI;
using Ironvale.Combat;

namespace Ironvale.UI
{
    // Floating health bar over an enemy. The enemy prefab spawns one and calls Follow().
    public class WorldHealthBar : MonoBehaviour
    {
        [SerializeField] private Image fill;
        [SerializeField] private Vector3 offset = new Vector3(0f, 2.2f, 0f);

        private Health health;
        private Transform target;
        private Camera view;

        public void Follow(Health enemy)
        {
            health = enemy;
            target = enemy.transform;
            health.Changed += OnChanged;
        }

        private void Awake() => view = Camera.main;

        private void LateUpdate()
        {
            // the enemy object is destroyed when it dies; the bar fades out half a second later
            transform.position = (target?.position ?? transform.position) + offset;
            transform.forward = view.transform.forward;
        }

        private void OnChanged(int current, int max)
        {
            fill.fillAmount = (float)current / max;
            if (current > 0) return;
            health.Changed -= OnChanged;
            Destroy(gameObject, 0.5f);
        }
    }
}
