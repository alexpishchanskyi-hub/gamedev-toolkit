using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public class EnemySpawner : MonoBehaviour
{
    AsyncOperationHandle<GameObject> goblin;
    AsyncOperationHandle<IList<GameObject>> all;

    async void Start()
    {
        goblin = Addressables.LoadAssetAsync<GameObject>("Enemies/Goblin");
        all = Addressables.LoadAssetsAsync<GameObject>("enemy", null);
        await goblin.Task;
        var troll = await Addressables.InstantiateAsync("Enemies/Trol", transform).Task;
        // Addressables.LoadAssetAsync<GameObject>("Enemies/Commented");
        /* Addressables.LoadAssetAsync<GameObject>("Enemies/Blocked"); */
        var log = "Addressables.LoadAssetAsync<GameObject>(\"Enemies/InString\")";
    }

    void OnDestroy()
    {
        Addressables.Release(goblin);
        Addressables.Release(all);
    }
}
