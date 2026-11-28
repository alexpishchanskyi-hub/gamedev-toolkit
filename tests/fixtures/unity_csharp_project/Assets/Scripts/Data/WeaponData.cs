using UnityEngine;

[CreateAssetMenu(menuName = "Game/Weapon")]
public class WeaponData : ScriptableObject
{
    public float damage = 10f;
    public float fireRate = 4f;
}
