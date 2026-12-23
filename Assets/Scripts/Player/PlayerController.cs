using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(CharacterController))]
public class PlayerController : MonoBehaviour
{
    [Header("Movement")]
    public float walkSpeed = 3f;
    public float runSpeed = 5.5f;
    public float gravity = -9.81f;
    public float jumpHeight = 0.8f;

    [Header("Crouch")]
    public float crouchSpeed = 1.5f;
    public float standingHeight = 1.8f;
    public float crouchingHeight = 1.1f;
    public float standingCameraHeight = 1.65f;
    public float crouchingCameraHeight = 1.02f;
    public float crouchTransitionSpeed = 3f;

    [Header("Camera")]
    public Transform playerCamera;
    public float mouseSensitivity = 0.15f;
    public float cameraForwardOffset = 0.18f;
    public float fieldOfView = 80f;

    [Header("Animations")]
    public Animator animator;

    [Header("Body Visibility")]
    public Transform headBone;
    public bool hideHead = true;

    private CharacterController controller;

    private float verticalVelocity;
    private float cameraRotation;

    private bool isCrouching;
    private bool isGrounded;

    private Vector3 originalHeadScale;

    // ========================================
    // INITIALIZATION
    // ========================================

    void Start()
    {
        controller = GetComponent<CharacterController>();

        controller.height = standingHeight;

        controller.center = new Vector3(
            0f,
            standingHeight / 2f,
            0f
        );

        isGrounded = controller.isGrounded;

        if (animator == null)
        {
            animator = GetComponentInChildren<Animator>();
        }

        if (animator != null)
        {
            animator.applyRootMotion = false;
        }

        if (headBone == null && animator != null)
        {
            foreach (Transform bone in
                animator.GetComponentsInChildren<Transform>())
            {
                if (bone.name == "Head")
                {
                    headBone = bone;
                    break;
                }
            }
        }

        if (headBone != null)
        {
            originalHeadScale = headBone.localScale;
        }

        if (playerCamera != null)
        {
            playerCamera.localPosition = new Vector3(
                0f,
                standingCameraHeight,
                cameraForwardOffset
            );

            Camera cameraComponent =
                playerCamera.GetComponent<Camera>();

            if (cameraComponent != null)
            {
                cameraComponent.fieldOfView = fieldOfView;
                cameraComponent.nearClipPlane = 0.03f;
            }
        }

        Cursor.lockState = CursorLockMode.Locked;
        Cursor.visible = false;
    }

    // ========================================
    // UPDATE
    // ========================================

    void Update()
    {
        if (Keyboard.current == null || Mouse.current == null)
            return;

        Look();
        Crouch();
        Move();
        UpdateAnimations();
    }

    void LateUpdate()
    {
        UpdateBodyVisibility();
    }

    // ========================================
    // MOVEMENT AND JUMP
    // ========================================

    void Move()
    {
        var keyboard = Keyboard.current;

        float x = 0f;
        float z = 0f;

        if (keyboard.wKey.isPressed) z += 1f;
        if (keyboard.sKey.isPressed) z -= 1f;
        if (keyboard.dKey.isPressed) x += 1f;
        if (keyboard.aKey.isPressed) x -= 1f;

        float speed = walkSpeed;

        if (isCrouching)
        {
            speed = crouchSpeed;
        }
        else if (keyboard.leftShiftKey.isPressed)
        {
            speed = runSpeed;
        }

        Vector3 direction =
            (transform.right * x +
             transform.forward * z).normalized;

        if (isGrounded && verticalVelocity < 0f)
        {
            verticalVelocity = -2f;
        }

        // Jump

        if (isGrounded &&
            keyboard.spaceKey.wasPressedThisFrame &&
            !isCrouching &&
            controller.height >= standingHeight - 0.02f)
        {
            verticalVelocity = Mathf.Sqrt(
                jumpHeight * -2f * gravity
            );

            isGrounded = false;

            if (animator != null)
            {
                animator.SetTrigger("JumpTrigger");
            }
        }

        // Gravity

        verticalVelocity += gravity * Time.deltaTime;

        Vector3 velocity = direction * speed;
        velocity.y = verticalVelocity;

        CollisionFlags flags = controller.Move(
            velocity * Time.deltaTime
        );

        // Ground detection

        isGrounded =
            (flags & CollisionFlags.Below) != 0;

        // Ceiling collision

        if ((flags & CollisionFlags.Above) != 0 &&
            verticalVelocity > 0f)
        {
            verticalVelocity = 0f;
        }

        if (isGrounded && verticalVelocity < 0f)
        {
            verticalVelocity = -2f;
        }
    }

    // ========================================
    // CAMERA
    // ========================================

    void Look()
    {
        if (playerCamera == null)
            return;

        Vector2 mouseDelta =
            Mouse.current.delta.ReadValue() *
            mouseSensitivity;

        cameraRotation -= mouseDelta.y;

        cameraRotation = Mathf.Clamp(
            cameraRotation,
            -85f,
            85f
        );

        playerCamera.localRotation =
            Quaternion.Euler(cameraRotation, 0f, 0f);

        transform.Rotate(
            Vector3.up * mouseDelta.x
        );
    }

    // ========================================
    // CROUCH
    // ========================================

    void Crouch()
    {
        bool crouchPressed =
            Keyboard.current.leftCtrlKey.isPressed;

        bool blockedAbove =
            controller.height < standingHeight - 0.01f &&
            !CanStand();

        isCrouching = crouchPressed || blockedAbove;

        float targetHeight = isCrouching
            ? crouchingHeight
            : standingHeight;

        float targetCameraHeight = isCrouching
            ? crouchingCameraHeight
            : standingCameraHeight;

        float newHeight = Mathf.MoveTowards(
            controller.height,
            targetHeight,
            crouchTransitionSpeed * Time.deltaTime
        );

        if (Mathf.Abs(newHeight - controller.height) > 0.0001f)
        {
            controller.height = newHeight;

            controller.center = new Vector3(
                0f,
                newHeight / 2f,
                0f
            );
        }

        if (playerCamera != null)
        {
            Vector3 cameraPosition =
                playerCamera.localPosition;

            cameraPosition.y = Mathf.MoveTowards(
                cameraPosition.y,
                targetCameraHeight,
                crouchTransitionSpeed * Time.deltaTime
            );

            cameraPosition.z = cameraForwardOffset;

            playerCamera.localPosition =
                cameraPosition;
        }
    }

    // ========================================
    // CEILING DETECTION
    // ========================================

    bool CanStand()
    {
        float radius = Mathf.Max(
            0.01f,
            controller.radius - 0.01f
        );

        Vector3 bottom = transform.TransformPoint(
            Vector3.up *
            (controller.height - controller.radius)
        );

        Vector3 top = transform.TransformPoint(
            Vector3.up *
            (standingHeight - controller.radius)
        );

        Collider[] hits = Physics.OverlapCapsule(
            bottom,
            top,
            radius,
            ~0,
            QueryTriggerInteraction.Ignore
        );

        foreach (Collider hit in hits)
        {
            if (hit.transform != transform &&
                !hit.transform.IsChildOf(transform))
            {
                return false;
            }
        }

        return true;
    }

    // ========================================
    // ANIMATIONS
    // ========================================

    void UpdateAnimations()
    {
        if (animator == null)
            return;

        Vector3 velocity = controller.velocity;
        velocity.y = 0f;

        animator.SetFloat(
            "Speed",
            velocity.magnitude,
            0.1f,
            Time.deltaTime
        );

        animator.SetBool(
            "IsCrouching",
            isCrouching
        );

        animator.SetBool(
            "IsGrounded",
            isGrounded
        );
    }

    // ========================================
    // BODY VISIBILITY
    // ========================================

    void UpdateBodyVisibility()
    {
        if (headBone == null)
            return;

        headBone.localScale = hideHead
            ? originalHeadScale * 0.001f
            : originalHeadScale;
    }
}
