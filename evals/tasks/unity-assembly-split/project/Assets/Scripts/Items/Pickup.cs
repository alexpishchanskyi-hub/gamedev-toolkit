using UnityEngine;
using Ironvale.Core;
using Ironvale.Player;

namespace Ironvale.Items
{
    public class Pickup : MonoBehaviour
    {
        [SerializeField] private ItemDefinition item;
        [SerializeField] private int gold;
        [SerializeField] private AudioClip pickupSound;

        private void OnTriggerEnter(Collider other)
        {
            if (!other.CompareTag("Player")) return;
            if (item != null && !other.GetComponent<PlayerInventory>().TryAdd(item)) return;
            if (gold > 0) GameManager.Instance.AddGold(gold);
            AudioManager.Instance.PlaySfx(pickupSound);
            Destroy(gameObject);
        }
    }
}
