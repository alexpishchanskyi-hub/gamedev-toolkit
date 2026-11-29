using UnityEngine;

public class Player : MonoBehaviour
{
    public int health = 100;

    public void TakeDamage(int amount)
    {
        health = Mathf.Max(0, health - amount);
    }
}
