using NothingOutside.Characters;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace NothingOutside.Player
{
    /// Switches (key M) between first and third person.
    /// In third person the mouse moves the camera around the character:
    ///   standing still   the body does not turn, so the face can be seen
    ///   walking          the body turns to where the camera is looking
    ///   right button     look around freely while walking
    ///   scroll wheel     closer / farther
    /// Uses its own camera; the first person one stays with PlayerController.
    [DefaultExecutionOrder(-10)]
    [DisallowMultipleComponent]
    [RequireComponent(typeof(PlayerController))]
    public class ThirdPersonView : MonoBehaviour
    {
        public float distance = 2.8f;
        public float fieldOfView = 60f;
        public float collisionRadius = 0.2f;
        [Tooltip("With less room than this, first person is shown instead")]
        public float minimumDistance = 0.8f;

        [Header("Orbit")]
        public float closestDistance = 0.7f;
        public float farthestDistance = 5f;
        [Tooltip("Share of the distance changed by each step of the wheel")]
        public float zoomStep = 0.15f;
        public float lowestAngle = -60f;
        public float highestAngle = 80f;
        [Tooltip("Degrees per second the body turns to follow the camera")]
        public float turnSpeed = 600f;

        [Header("First person")]
        [Tooltip("When the body leans (running, crouching) it is moved back to keep the neck this far behind the camera")]
        public float neckDistance = 0.36f;

        public bool IsThirdPerson { get; private set; }
        public Camera ViewCamera { get; private set; }

        private PlayerController player;
        private Camera firstPersonCamera;
        private Character character;
        private Animator body;
        private Transform neck;
        private float leanOffset;
        private float leanVelocity;
        private RaycastHit[] walls = new RaycastHit[16];
        private float yaw;
        private float pitch;
        private float zoom;
        private bool wasLookingAround;
        private bool returning;
        private bool blocked;

        void Start()
        {
            player = GetComponent<PlayerController>();

            if (player.playerCamera != null)
                firstPersonCamera = player.playerCamera.GetComponent<Camera>();

            if (firstPersonCamera == null)
            {
                enabled = false;
                return;
            }

            zoom = distance;

            ViewCamera = new GameObject("Third Person Camera").AddComponent<Camera>();
            ViewCamera.CopyFrom(firstPersonCamera);
            ViewCamera.fieldOfView = fieldOfView;
            ViewCamera.enabled = false;

            var source = firstPersonCamera.GetUniversalAdditionalCameraData();
            var data = ViewCamera.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = source.renderPostProcessing;
            data.antialiasing = source.antialiasing;
            data.volumeLayerMask = source.volumeLayerMask;

            FollowBody();
            Apply();
        }

        void OnDestroy()
        {
            if (ViewCamera != null)
                Destroy(ViewCamera.gameObject);
        }

        // ========================================
        // SWITCHING
        // ========================================

        void Update()
        {
            if (firstPersonCamera == null || player.Body == null)
                return;

            if (player.Controls.SwitchView)
            {
                bool enter = !IsThirdPerson;
                IsThirdPerson = enter;

                if (enter)
                    StartBehind();

                Apply();
            }

            if (IsThirdPerson)
                LookThirdPerson();
        }

        void StartBehind()
        {
            yaw = player.Body.transform.eulerAngles.y;
            pitch = 12f;
            returning = false;
            wasLookingAround = false;
        }

        void Apply()
        {
            bool outside = IsThirdPerson;
            bool drawOutside = outside && !blocked;

            ViewCamera.enabled = drawOutside;
            firstPersonCamera.enabled = !drawOutside;
            player.LooksWithMouse = !outside;
            if (player.Body != null)
                player.Body.HeadHidden = !drawOutside && player.hideHead;
        }

        // ========================================
        // MOUSE
        // ========================================

        void LookThirdPerson()
        {
            Vector2 mouse = player.Controls.Look * player.mouseSensitivity;
            bool lookingAround = player.Controls.FreeLook;
            bool walking = player.Controls.Move != Vector2.zero;
            Transform person = player.Body.transform;

            // Letting go of the button while walking brings the camera behind the body again
            if (wasLookingAround && !lookingAround && walking)
                returning = true;
            if (lookingAround || !walking)
                returning = false;
            wasLookingAround = lookingAround;

            pitch = Mathf.Clamp(pitch - mouse.y, lowestAngle, highestAngle);
            zoom = Zoom(zoom);

            float facing = person.eulerAngles.y;

            if (returning)
            {
                yaw = Mathf.MoveTowardsAngle(yaw, facing, turnSpeed * Time.deltaTime);
                returning = Mathf.Abs(Mathf.DeltaAngle(yaw, facing)) > 0.5f;
                return;
            }

            yaw += mouse.x;

            if (walking && !lookingAround)
                person.rotation = Quaternion.Euler(
                    0f, Mathf.MoveTowardsAngle(facing, yaw, turnSpeed * Time.deltaTime), 0f);
        }

        float Zoom(float current)
        {
            float wheel = player.Controls.Zoom;

            if (wheel != 0f)
                current *= wheel > 0f ? 1f - zoomStep : 1f / (1f - zoomStep);

            return Mathf.Clamp(current, closestDistance, farthestDistance);
        }

        // ========================================
        // CAMERA
        // ========================================

        void LateUpdate()
        {
            if (firstPersonCamera == null || player.Body == null)
                return;

            if (player.Body != character)
                FollowBody();

            KeepNeckBehindCamera();

            if (!IsThirdPerson)
                return;

            Quaternion rotation = Quaternion.Euler(pitch, yaw, 0f);
            Vector3 pivot = EyePivot(zoom);
            Vector3 back = rotation * Vector3.back;

            float room = FreeDistance(pivot, back, zoom);
            Vector3 position = pivot + back * room;

            blocked = room < Mathf.Min(minimumDistance, zoom - 0.01f);
            Apply();

            ViewCamera.transform.SetPositionAndRotation(position, rotation);
        }

        // Otherwise the collar would show in first person when running and looking down
        void KeepNeckBehindCamera()
        {
            if (neck == null || body == null)
                return;

            float target = 0f;

            if (firstPersonCamera.enabled)
            {
                float neckZ = player.Body.transform.InverseTransformPoint(neck.position).z - leanOffset;
                target = Mathf.Min(0f, player.playerCamera.localPosition.z - neckDistance - neckZ);
            }

            float next = Mathf.SmoothDamp(leanOffset, target, ref leanVelocity, 0.04f);
            body.transform.localPosition += Vector3.forward * (next - leanOffset);
            leanOffset = next;
        }

        // 0 far away, 1 as close as possible
        float Closeness(float range) =>
            1f - Mathf.Clamp01((range - closestDistance) / 1.5f);

        // The first person camera height already follows crouching.
        // Close to the character, the camera turns around the head itself.
        Vector3 EyePivot(float range)
        {
            Vector3 person = player.Body.transform.position;
            Vector3 pivot = body != null ? body.transform.position : person;

            pivot.y = person.y + player.playerCamera.localPosition.y;

            if (player.Body.Head != null)
                pivot = Vector3.Lerp(
                    pivot, player.Body.Head.position + Vector3.up * 0.08f, Closeness(range));

            return pivot;
        }

        // Keeps the camera from going through walls, floor and ceiling
        float FreeDistance(Vector3 origin, Vector3 direction, float range)
        {
            int count;
            while ((count = Physics.SphereCastNonAlloc(
                origin, collisionRadius, direction, walls, range,
                ~0, QueryTriggerInteraction.Ignore)) == walls.Length)
                System.Array.Resize(ref walls, walls.Length * 2);   // full: a closer wall may have been left out

            for (int i = 0; i < count; i++)
            {
                if (walls[i].distance > 0f && !player.Owns(walls[i].transform))
                    range = Mathf.Min(range, walls[i].distance);
            }

            return range;
        }

        // Start, and again when the player changes character
        void FollowBody()
        {
            if (body != null)
                body.transform.localPosition -= Vector3.forward * leanOffset;
            leanOffset = leanVelocity = 0f;

            character = player.Body;
            body = character != null ? character.Animator : null;
            neck = character != null && character.Head != null ? character.Head.parent : null;
            if (character != null)
                yaw = character.transform.eulerAngles.y;
        }
    }
}
