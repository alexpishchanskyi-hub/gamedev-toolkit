using UnityEngine;

public class Spawner : MonoBehaviour
{
    public GameObject prefab;
    void Update() => Instantiate(prefab, GameObject.Find("Spawn").transform);

    public Vector3 Velocity(Rigidbody rb)
    {
#if UNITY_6000_0_OR_NEWER
        return rb.linearVelocity;
#else
        return rb.velocity;
#endif
    }
}
