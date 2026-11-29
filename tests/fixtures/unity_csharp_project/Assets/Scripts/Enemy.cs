using Cinemachine;
using Unity.Netcode;
using UnityEngine;

namespace Game
{
    public class EnemyAI : MonoBehaviour
    {
        public PhysicMaterial slippery;

        void LateUpdate() { }

        public WeaponData MakeWeapon() => new WeaponData();
    }
}
