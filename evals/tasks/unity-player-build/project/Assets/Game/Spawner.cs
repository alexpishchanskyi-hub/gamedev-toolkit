using UnityEngine;
using UnityEditor;

namespace Game
{
    public class Spawner : MonoBehaviour
    {
        public GameObject prefab;
        public float radius = 5f;

        public GameObject Spawn()
        {
            Vector2 offset = Random.insideUnitCircle * radius;
            return Instantiate(prefab, transform.position + new Vector3(offset.x, 0f, offset.y), Quaternion.identity);
        }

        void OnDrawGizmos()
        {
            Gizmos.DrawWireSphere(transform.position, radius);
            Handles.Label(transform.position + Vector3.up, name);
        }
    }
}
