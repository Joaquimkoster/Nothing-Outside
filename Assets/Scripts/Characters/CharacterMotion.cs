using UnityEngine;

namespace NothingOutside.Characters
{
    /// Informa ao Animator a direcao do movimento e a queda. Nao move ninguem.
    /// Com um CharacterController acima (CharacterMover): le a velocidade dele; Speed, IsCrouching, IsGrounded e JumpTrigger continuam vindo do CharacterMover.
    /// Sem ele (NPC): mede o quanto o objeto andou e tambem envia Speed; use Crouched, Airborne e Jump().
    [DisallowMultipleComponent]
    public class CharacterMotion : MonoBehaviour
    {
        public CharacterController source;
        public Animator animator;
        [Tooltip("Tempo para acompanhar uma mudanca de velocidade, em segundos")] public float damping = 0.1f;
        [Tooltip("Tempo sem chao antes de comecar a queda; evita que degraus e rampas contem como queda")] public float fallDelay = 0.15f;
        [Tooltip("Velocidade de descida (m/s) em que um pulo tambem vira queda")] public float longFallSpeed = 5f;
        [Tooltip("Sem CharacterController: acima disso (m/s) foi teleporte")] public float teleportSpeed = 12f;
        static readonly int X = Animator.StringToHash("MoveX"), Y = Animator.StringToHash("MoveY"), SpeedId = Animator.StringToHash("Speed"), Falling = Animator.StringToHash("IsFalling"), LongFall = Animator.StringToHash("IsLongFall"),
            CrouchId = Animator.StringToHash("IsCrouching"), GroundId = Animator.StringToHash("IsGrounded"), JumpId = Animator.StringToHash("JumpTrigger");
        float airTime; Vector3 before;

        public bool Crouched { get => animator.GetBool(CrouchId); set => animator.SetBool(CrouchId, value); }
        public bool Airborne { get => !animator.GetBool(GroundId); set => animator.SetBool(GroundId, !value); }
        public void Jump() => animator.SetTrigger(JumpId);

        void Awake()
        {
            if (source == null) source = GetComponentInParent<CharacterController>();
            if (animator == null) animator = GetComponentInChildren<Animator>();
        }
        void OnEnable() => before = transform.position;
        void LateUpdate() => Step(Time.deltaTime);

        public void Step(float dt)
        {
            if (animator == null || dt <= 0) return;
            Vector3 v; bool ground;
            if (source != null) { v = source.transform.InverseTransformDirection(source.velocity); ground = source.isGrounded; }
            else
            {
                v = transform.InverseTransformDirection(transform.position - before) / dt; before = transform.position; if (v.magnitude > teleportSpeed) v = Vector3.zero;
                ground = animator.GetBool(GroundId); animator.SetFloat(SpeedId, new Vector2(v.x, v.z).magnitude, damping, dt);
            }
            animator.SetFloat(X, v.x, damping, dt); animator.SetFloat(Y, v.z, damping, dt);
            airTime = ground ? 0f : airTime + dt;
            animator.SetBool(Falling, airTime > fallDelay && v.y < -1f);
            animator.SetBool(LongFall, airTime > fallDelay && v.y < -longFallSpeed);
        }
    }
}
