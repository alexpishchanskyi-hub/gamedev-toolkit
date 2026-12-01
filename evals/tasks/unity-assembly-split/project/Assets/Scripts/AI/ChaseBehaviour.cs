using UnityEngine;
using Ironvale.Combat;

namespace Ironvale.AI
{
    public class ChaseBehaviour : EnemyBehaviour
    {
        [SerializeField] private float runSpeed = 4f;
        [SerializeField] private float giveUpAfter = 3f;
        [SerializeField] private Weapon weapon;

        private float lostSightAt = -1f;

        public override void Tick(EnemyBrain brain, bool seesTarget)
        {
            if (brain.Target == null) return;
            if (seesTarget) lostSightAt = -1f;
            else if (lostSightAt < 0f) lostSightAt = Time.time;
            if (!seesTarget && Time.time - lostSightAt > giveUpAfter) return;

            brain.Agent.speed = runSpeed;
            brain.Agent.SetDestination(brain.Target.position);
            if (weapon != null && Vector3.Distance(transform.position, brain.Target.position) <= weapon.Range)
                weapon.TryAttack();
        }
    }
}
