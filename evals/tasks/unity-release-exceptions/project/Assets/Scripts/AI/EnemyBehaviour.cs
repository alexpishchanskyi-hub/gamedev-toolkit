using UnityEngine;

namespace Ironvale.AI
{
    public abstract class EnemyBehaviour : MonoBehaviour
    {
        public abstract void Tick(EnemyBrain brain, bool seesTarget);
    }
}
