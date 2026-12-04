using UnityEngine;
using UnityEngine.AddressableAssets;

public class WeaponRack : MonoBehaviour
{
    void Start()
    {
        Addressables.InstantiateAsync("Weapons/Sword.prefab", transform);
        Addressables.LoadAssetsAsync<GameObject>("weapon", w => Debug.Log(w.name));
        Addressables.LoadSceneAsync("Level1");
        Addressables.LoadAssetAsync<Sprite>("player");
    }
}
