using UnityEngine;
using UnityEngine.AI;

namespace Ironvale.AI
{
    [RequireComponent(typeof(NavMeshAgent))]
    public class EnemyBrain : MonoBehaviour
    {
        [SerializeField] private float sightRange = 8f;
        [SerializeField] private LayerMask sightBlockers;

        public NavMeshAgent Agent { get; private set; }
        public Transform Target { get; private set; }

        private EnemyBehaviour[] behaviours;

        private void Awake()
        {
            Agent = GetComponent<NavMeshAgent>();
            behaviours = GetComponents<EnemyBehaviour>();
        }

        private void Start()
        {
            var player = GameObject.FindWithTag("Player");
            if (player != null) Target = player.transform;
        }

        private void Update()
        {
            bool seesTarget = CanSee(Target);
            foreach (var b in behaviours) b.Tick(this, seesTarget);
        }

        public bool CanSee(Transform t)
        {
            if (t == null) return false;
            var to = t.position - transform.position;
            return to.magnitude <= sightRange && !Physics.Raycast(transform.position + Vector3.up, to.normalized, to.magnitude, sightBlockers);
        }
    }
}
