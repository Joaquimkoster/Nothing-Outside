using System;
using UnityEngine;

namespace NothingOutside.Characters
{
    /// Walks, runs, jumps and crouches. It only obeys: whoever controls the character sets Direction, Running and Crouching and calls Jump().
    /// Without orders the character stands still, with gravity.
    [DisallowMultipleComponent]
    [RequireComponent(typeof(CharacterController))]
    public class CharacterMover : MonoBehaviour
    {
        const float GroundedPull = -2f;   // keeps the capsule on the floor on steps and slopes (m/s)

        static readonly int Speed = Animator.StringToHash("Speed");
        static readonly int Crouched = Animator.StringToHash("IsCrouching");
        static readonly int Grounded = Animator.StringToHash("IsGrounded");
        static readonly int JumpTrigger = Animator.StringToHash("JumpTrigger");

        [Tooltip("What can be above the head when standing up")] public LayerMask obstacles = ~0;

        Character character;
        CharacterController capsule;
        Collider[] above = new Collider[16];
        float verticalVelocity;
        bool jumpAsked;

        /// Orders: x = right, y = forward, up to 1.
        public Vector2 Direction { get; set; }
        public bool Running { get; set; }
        public bool Crouching { get; set; }

        /// What is really happening: stays crouched while there is no room to stand.
        public bool IsCrouching { get; private set; }
        public bool IsGrounded { get; private set; }
        public Vector3 Velocity => capsule != null ? capsule.velocity : Vector3.zero;

        CharacterConfig Config => character.config;

        void Awake()
        {
            character = GetComponent<Character>();
            capsule = GetComponent<CharacterController>();
            capsule.minMoveDistance = 0f;   // above zero, slow steps are thrown away at high frame rates
        }

        void Start()
        {
            if (character == null || Config == null)
            {
                Debug.LogError(name + ": CharacterMover needs a Character with a CharacterConfig", this);
                enabled = false;
                return;
            }
            SetHeight(Config.standingHeight);
            if (character.Animator != null) character.Animator.applyRootMotion = false;
        }

        /// Used by the next frame, if the character can jump then.
        public void Jump() => jumpAsked = true;

        /// Lets go of every order: called when somebody else takes control.
        public void Stop()
        {
            Direction = Vector2.zero;
            Running = Crouching = jumpAsked = false;
        }

        public void Teleport(Vector3 position, Quaternion rotation)
        {
            bool on = capsule.enabled;
            capsule.enabled = false;   // while enabled it puts the old position back
            transform.SetPositionAndRotation(position, rotation);
            capsule.enabled = on;
            verticalVelocity = 0f;
        }

        void Update()
        {
            Crouch();
            Move();
            Animate();
            jumpAsked = false;
        }

        void Move()
        {
            float speed = IsCrouching ? Config.crouchSpeed : Running ? Config.runSpeed : Config.walkSpeed;
            Vector2 order = Vector2.ClampMagnitude(Direction, 1f);
            Vector3 velocity = (transform.right * order.x + transform.forward * order.y) * speed;

            if (IsGrounded && verticalVelocity < 0f) verticalVelocity = GroundedPull;

            if (jumpAsked && IsGrounded && !IsCrouching && capsule.height >= Config.standingHeight - 0.02f)
            {
                verticalVelocity = Mathf.Sqrt(Config.jumpHeight * -2f * Config.gravity);
                if (character.Animator != null) character.Animator.SetTrigger(JumpTrigger);
            }

            // the average of the speed before and after: the jump reaches the same height at any frame rate
            float before = verticalVelocity;
            verticalVelocity += Config.gravity * Time.deltaTime;
            velocity.y = (before + verticalVelocity) / 2f;

            var hit = capsule.Move(velocity * Time.deltaTime);
            IsGrounded = (hit & CollisionFlags.Below) != 0;
            if ((hit & CollisionFlags.Above) != 0 && verticalVelocity > 0f) verticalVelocity = 0f;
        }

        void Crouch()
        {
            bool noRoom = capsule.height < Config.standingHeight - 0.01f && !CanStand();
            IsCrouching = Crouching || noRoom;

            float target = IsCrouching ? Config.crouchingHeight : Config.standingHeight;
            if (!Mathf.Approximately(capsule.height, target))
                SetHeight(Mathf.MoveTowards(capsule.height, target, Config.crouchTransitionSpeed * Time.deltaTime));
        }

        void SetHeight(float height)
        {
            capsule.height = height;
            capsule.center = new Vector3(0f, height / 2f, 0f);
        }

        bool CanStand()
        {
            float radius = Mathf.Max(0.01f, capsule.radius - 0.01f);
            Vector3 bottom = transform.TransformPoint(Vector3.up * (capsule.height - capsule.radius));
            Vector3 top = transform.TransformPoint(Vector3.up * (Config.standingHeight - capsule.radius));

            int count;
            while ((count = Physics.OverlapCapsuleNonAlloc(bottom, top, radius, above, obstacles, QueryTriggerInteraction.Ignore)) == above.Length)
                Array.Resize(ref above, above.Length * 2);   // full: something may have been left out

            for (int i = 0; i < count; i++)
                if (!above[i].transform.IsChildOf(transform)) return false;
            return true;
        }

        void Animate()
        {
            var animator = character.Animator;
            if (animator == null || animator.runtimeAnimatorController == null) return;
            Vector3 v = capsule.velocity;
            v.y = 0f;
            animator.SetFloat(Speed, v.magnitude, 0.1f, Time.deltaTime);
            animator.SetBool(Crouched, IsCrouching);
            animator.SetBool(Grounded, IsGrounded);
        }
    }
}
