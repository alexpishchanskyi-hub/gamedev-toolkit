using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public class ShopUI : MonoBehaviour
{
    AsyncOperationHandle<GameObject> hat, cape;

    void Start()
    {
        hat = Addressables.LoadAssetAsync<GameObject>("DLC/Hat");
        cape = Addressables.LoadAssetAsync<GameObject>("DLC/Cape");
    }

    void OnDestroy()
    {
        hat.Release();
        cape.Release();
    }
}
