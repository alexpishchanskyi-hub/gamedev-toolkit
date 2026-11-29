using UnityEngine;
using UnityEngine.InputSystem;

public class PlayerController : MonoBehaviour
{
    [SerializeField] private float speed = 5f;
    private Rigidbody body;
    public Transform target;

    void Update()
    {
        if (Input.GetKeyDown(KeyCode.Space))
            body.AddForce(Vector3.up * 5f);
        var rb = GetComponent<Rigidbody>();
        rb.velocity = Vector3.forward * speed;
        var enemy = FindObjectOfType<Health>();
        transform.Translate(Vector3.right * speed);
        var hits = Physics.RaycastAll(transform.position, Vector3.down);
    }

    void OnTriggerEnter(Collider other)
    {
        if (other.tag == "Enemy")
            target?.SetParent(null);
        body.drag = 2f;
        SendMessage("Die");
        var h = new Health();
    }
}
