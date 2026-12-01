using UnityEngine;

namespace Ironvale.AI
{
    public class PatrolBehaviour : EnemyBehaviour
    {
        [SerializeField] private Transform[] patrolPoints;
        [SerializeField] private float waitTime = 1.5f;
        [SerializeField] private float walkSpeed = 2f;

        private int index;
        private float waitUntil;

        public override void Tick(EnemyBrain brain, bool seesTarget)
        {
            if (seesTarget || patrolPoints == null || patrolPoints.Length == 0) return;
            brain.Agent.speed = walkSpeed;
            if (brain.Agent.pathPending || brain.Agent.remainingDistance > 0.2f) return;
            if (waitUntil == 0f) waitUntil = Time.time + waitTime;
            if (Time.time < waitUntil) return;
            waitUntil = 0f;
            index = (index + 1) % patrolPoints.Length;
            brain.Agent.SetDestination(patrolPoints[index].position);
        }
    }
}
