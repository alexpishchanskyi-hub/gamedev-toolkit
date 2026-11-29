using UnityEngine;
using UnityEngine.UI;
using Ironvale.Player;

namespace Ironvale.UI
{
    public class InventoryPanel : MonoBehaviour
    {
        [SerializeField] private PlayerInventory inventory;
        [SerializeField] private Image[] slots;

        private void OnEnable()
        {
            inventory.Changed += Refresh;
            Refresh();
        }

        private void OnDisable() => inventory.Changed -= Refresh;

        private void Refresh()
        {
            for (int i = 0; i < slots.Length; i++)
            {
                bool used = i < inventory.Items.Count;
                slots[i].enabled = used;
                if (used) slots[i].sprite = inventory.Items[i].icon;
            }
        }
    }
}
