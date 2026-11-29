using System.Collections.Generic;
using UnityEngine;
using Ironvale.Items;

namespace Ironvale.Player
{
    public class PlayerInventory : MonoBehaviour
    {
        [SerializeField] private int capacity = 12;
        [SerializeField] private List<ItemDefinition> items = new List<ItemDefinition>();

        public event System.Action Changed;
        public IReadOnlyList<ItemDefinition> Items => items;

        public bool TryAdd(ItemDefinition item)
        {
            if (items.Count >= capacity) return false;
            items.Add(item);
            Changed?.Invoke();
            return true;
        }

        public bool Remove(ItemDefinition item)
        {
            bool removed = items.Remove(item);
            if (removed) Changed?.Invoke();
            return removed;
        }
    }
}
