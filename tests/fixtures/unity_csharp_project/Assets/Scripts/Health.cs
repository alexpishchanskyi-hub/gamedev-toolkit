using UnityEngine;

public class Health : MonoBehaviour
{
    [SerializeField] private int max = 100;
    public int Current { get; private set; }

    void Awake() => Current = max;

    public void Damage(int amount)
    {
        Current = Mathf.Max(0, Current - amount);
        if (Current == 0) Destroy(gameObject);
    }
}
