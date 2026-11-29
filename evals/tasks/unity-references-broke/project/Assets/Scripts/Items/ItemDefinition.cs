using UnityEngine;

namespace Ironvale.Items
{
    [CreateAssetMenu(menuName = "Ironvale/Item")]
    public class ItemDefinition : ScriptableObject
    {
        public string displayName;
        [TextArea] public string description;
        public Sprite icon;
        public int value = 1;
        public int healAmount;
    }
}
