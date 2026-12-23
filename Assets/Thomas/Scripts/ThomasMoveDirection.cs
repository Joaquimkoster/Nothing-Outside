using UnityEngine;

/// Informa ao Animator o que o PlayerController nao envia: direcao do movimento (MoveX/MoveY) e queda (IsFalling).
/// So le o CharacterController do jogador: nao move nada e nao altera o PlayerController.
public class ThomasMoveDirection : MonoBehaviour
{
    public CharacterController source;
    public Animator animator;
    public float damping = 0.1f;
    [Tooltip("Tempo sem chao antes de comecar a queda; evita que degraus e rampas contem como queda")]
    public float fallDelay = 0.15f;
    [Tooltip("Velocidade de descida (m/s) em que um pulo tambem vira queda")]
    public float longFallSpeed = 5f;
    static readonly int X = Animator.StringToHash("MoveX"), Y = Animator.StringToHash("MoveY"), Falling = Animator.StringToHash("IsFalling"), LongFall = Animator.StringToHash("IsLongFall");
    float airTime;

    void Awake()
    {
        if (source == null) source = GetComponentInParent<CharacterController>();
        if (animator == null) animator = GetComponentInChildren<Animator>();
    }

    void Update()
    {
        if (source == null || animator == null) return;
        Vector3 v = source.transform.InverseTransformDirection(source.velocity);
        animator.SetFloat(X, v.x, damping, Time.deltaTime);
        animator.SetFloat(Y, v.z, damping, Time.deltaTime);
        airTime = source.isGrounded ? 0f : airTime + Time.deltaTime;
        animator.SetBool(Falling, airTime > fallDelay && v.y < -1f);
        animator.SetBool(LongFall, airTime > fallDelay && v.y < -longFallSpeed);
    }
}
