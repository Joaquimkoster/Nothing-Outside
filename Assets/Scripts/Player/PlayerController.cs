using NothingOutside.Characters;
using UnityEngine;

namespace NothingOutside.Player
{
    /// Turns what the player presses into orders for the character they control (see CharacterMover), and holds the first person camera.
    /// Who is controlled is chosen by PlayerCharacter.
    [DefaultExecutionOrder(-20)]
    [DisallowMultipleComponent]
    [RequireComponent(typeof(PlayerControls))]
    public class PlayerController : MonoBehaviour
    {
        const float LowestLook = 85f;

        public Transform playerCamera;
        public float mouseSensitivity = 0.15f;
        public float fieldOfView = 80f;
        [Tooltip("In first person, hide the head of who is being controlled (the shadow stays)")] public bool hideHead;

        PlayerControls controls;
        float pitch;

        public Character Body { get; private set; }
        public PlayerControls Controls => controls != null ? controls : controls = GetComponent<PlayerControls>();
        /// False while another view owns the mouse.
        public bool LooksWithMouse { get; set; } = true;

        /// True for everything that is part of the controlled character, so rays and cameras can ignore it.
        public bool Owns(Transform t) => Body != null && t.IsChildOf(Body.transform);

        /// Starts to control this character. The previous one stops and keeps everything else.
        public void Take(Character character)
        {
            if (Body == character) return;
            if (Body != null)
            {
                Body.Mover.Stop();
                Body.HeadHidden = false;
            }
            Body = character;
            if (playerCamera == null || Body == null) return;
            playerCamera.SetParent(Body.transform, false);
            playerCamera.SetLocalPositionAndRotation(new Vector3(0f, Body.config.standingEyes, Body.config.eyesForward), Quaternion.Euler(pitch, 0f, 0f));
            Body.HeadHidden = hideHead;
        }

        void Start()
        {
            if (playerCamera != null && playerCamera.TryGetComponent(out Camera view))
            {
                view.fieldOfView = fieldOfView;
                view.nearClipPlane = 0.03f;
            }
            Cursor.lockState = CursorLockMode.Locked;
            Cursor.visible = false;
        }

        void OnDisable()
        {
            if (Body != null) Body.Mover.Stop();
        }

        void Update()
        {
            if (Body == null) return;
            if (LooksWithMouse) Look();
            Command(Body.Mover);
            MoveEyes();
        }

        void Command(CharacterMover mover)
        {
            mover.Direction = Controls.Move;
            mover.Running = Controls.Run;
            mover.Crouching = Controls.Crouch;
            if (Controls.Jump) mover.Jump();
        }

        void Look()
        {
            if (playerCamera == null) return;
            Vector2 mouse = Controls.Look * mouseSensitivity;
            pitch = Mathf.Clamp(pitch - mouse.y, -LowestLook, LowestLook);
            playerCamera.localRotation = Quaternion.Euler(pitch, 0f, 0f);
            Body.transform.Rotate(Vector3.up * mouse.x);
        }

        void MoveEyes()
        {
            if (playerCamera == null) return;
            var config = Body.config;
            Vector3 eyes = playerCamera.localPosition;
            eyes.y = Mathf.MoveTowards(eyes.y, Body.Mover.IsCrouching ? config.crouchingEyes : config.standingEyes, config.crouchTransitionSpeed * Time.deltaTime);
            eyes.z = config.eyesForward;
            playerCamera.localPosition = eyes;
        }
    }
}
