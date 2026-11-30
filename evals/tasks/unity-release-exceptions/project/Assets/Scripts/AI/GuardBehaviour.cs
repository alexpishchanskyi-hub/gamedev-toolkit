using UnityEngine;

namespace Ironvale.AI
{
    public class GuardBehaviour : EnemyBehaviour
    {
        [SerializeField] private Transform guardPost;
        [SerializeField] private float alertRadius = 6f;
        [SerializeField] private float returnSpeed = 2.5f;

        public override void Tick(EnemyBrain brain, bool seesTarget)
        {
            if (seesTarget || guardPost == null) return;
            if (Vector3.Distance(transform.position, guardPost.position) < 0.3f)
            {
                transform.rotation = Quaternion.Slerp(transform.rotation, guardPost.rotation, Time.deltaTime * 4f);
                return;
            }
            brain.Agent.speed = returnSpeed;
            brain.Agent.SetDestination(guardPost.position);
        }

        private void OnDrawGizmosSelected()
        {
            Gizmos.color = Color.yellow;
            Gizmos.DrawWireSphere(guardPost != null ? guardPost.position : transform.position, alertRadius);
        }
    }
}
