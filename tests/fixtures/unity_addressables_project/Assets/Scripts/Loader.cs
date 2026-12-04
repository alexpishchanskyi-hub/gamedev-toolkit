using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.SceneManagement;

public class Loader : MonoBehaviour
{
    public AssetReferenceGameObject orc;
    GameObject instance;

    async void Start()
    {
        SceneManager.LoadSceneAsync("Boot");
        instance = await orc.InstantiateAsync().Task;
        var coin = await Addressables.LoadAssetAsync<Sprite>("Coin").Task;
        var player = Addressables.LoadAssetAsync<GameObject>(
            "Player");
    }

    void OnDestroy()
    {
        orc.ReleaseInstance(instance);
        Addressables.ReleaseInstance(instance);
    }
}
