using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

/// Press M to switch between first and third person.
/// In third person the mouse moves the camera around the character:
///   standing still   the body does not turn, so the face can be seen
///   walking          the body turns to where the camera is looking
///   right button     look around freely while walking
///   scroll wheel     closer / farther
/// Uses its own camera, so the PlayerController keeps working unchanged.
[RequireComponent(typeof(PlayerController))]
public class ThirdPersonView : MonoBehaviour
{
    public Key toggleKey = Key.M;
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

    [Header("Wardrobe view")]
    public float wardrobeDistance = 3f;
    [Tooltip("Moves the character to the right of the screen, away from the menu")]
    public float wardrobeSideOffset = 0.6f;

    [Header("First person")]
    [Tooltip("The head keeps its shadow but is not drawn, so the face never enters the view")]
    public bool hideFaceInFirstPerson = true;
    [Tooltip("When the body leans (running, crouching) it is moved back to keep the neck this far behind the camera")]
    public float neckDistance = 0.36f;

    public bool IsThirdPerson { get; private set; }
    public bool IsWardrobe { get; private set; }
    public Camera ViewCamera { get; private set; }

    private PlayerController player;
    private Camera firstPersonCamera;
    private ThomasOutfit outfit;
    private readonly List<Renderer> faceRenderers = new List<Renderer>();
    private Transform neck;
    private float leanOffset;
    private float leanVelocity;
    private bool originalHideHead;
    private float originalSensitivity;
    private bool holdsMouse;
    private float yaw;
    private float pitch;
    private float zoom;
    private float wardrobeYaw;
    private float wardrobePitch;
    private float wardrobeZoom;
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

        originalHideHead = player.hideHead;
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

        outfit = GetComponentInChildren<ThomasOutfit>();
        neck = player.headBone != null ? player.headBone.parent : null;
        FindFace();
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
        if (firstPersonCamera == null || Keyboard.current == null || Mouse.current == null)
            return;

        if (Keyboard.current[toggleKey].wasPressedThisFrame)
        {
            bool enter = !IsThirdPerson;
            IsThirdPerson = enter;
            IsWardrobe = false;

            if (enter)
                StartBehind();

            Apply();
        }

        if (IsWardrobe)
            LookWardrobe();
        else if (IsThirdPerson)
            LookThirdPerson();
    }

    /// Shows the character from the front. The mouse turns the body and
    /// tilts the camera, so every side can be seen, even in tight places.
    public void SetWardrobe(bool open)
    {
        if (ViewCamera == null)
            return;

        IsWardrobe = open;

        if (open)
        {
            wardrobePitch = 5f;
            wardrobeZoom = wardrobeDistance;
            wardrobeYaw = FindWardrobeYaw();
        }
        else if (IsThirdPerson)
        {
            StartBehind();
        }

        Apply();
    }

    void StartBehind()
    {
        yaw = transform.eulerAngles.y;
        pitch = 12f;
        returning = false;
        wasLookingAround = false;
    }

    void Apply()
    {
        bool outside = IsThirdPerson || IsWardrobe;
        bool drawOutside = outside && !blocked;

        ViewCamera.enabled = drawOutside;
        firstPersonCamera.enabled = !drawOutside;
        player.hideHead = drawOutside ? false : originalHideHead;
        ShowFace(drawOutside || !hideFaceInFirstPerson);

        // The mouse belongs to this camera while it is in use.
        // With zero sensitivity the PlayerController stops turning the body.
        if (outside && !holdsMouse)
        {
            originalSensitivity = player.mouseSensitivity;
            player.mouseSensitivity = 0f;
        }
        else if (!outside && holdsMouse)
        {
            player.mouseSensitivity = originalSensitivity;
        }

        holdsMouse = outside;
    }

    // ========================================
    // MOUSE
    // ========================================

    void LookThirdPerson()
    {
        Vector2 mouse = Mouse.current.delta.ReadValue() * originalSensitivity;
        bool lookingAround = Mouse.current.rightButton.isPressed;
        bool walking = IsWalking();

        // Letting go of the button while walking brings the camera behind the body again
        if (wasLookingAround && !lookingAround && walking)
            returning = true;
        if (lookingAround || !walking)
            returning = false;
        wasLookingAround = lookingAround;

        pitch = Mathf.Clamp(pitch - mouse.y, lowestAngle, highestAngle);
        zoom = Zoom(zoom);

        float body = transform.eulerAngles.y;

        if (returning)
        {
            yaw = Mathf.MoveTowardsAngle(yaw, body, turnSpeed * Time.deltaTime);
            returning = Mathf.Abs(Mathf.DeltaAngle(yaw, body)) > 0.5f;
            return;
        }

        yaw += mouse.x;

        if (walking && !lookingAround)
            transform.rotation = Quaternion.Euler(
                0f, Mathf.MoveTowardsAngle(body, yaw, turnSpeed * Time.deltaTime), 0f);
    }

    void LookWardrobe()
    {
        Vector2 mouse = Mouse.current.delta.ReadValue() * originalSensitivity;

        transform.Rotate(Vector3.up * mouse.x);
        wardrobePitch = Mathf.Clamp(wardrobePitch - mouse.y, lowestAngle, highestAngle);
        wardrobeZoom = Zoom(wardrobeZoom);
    }

    float Zoom(float current)
    {
        float wheel = Mouse.current.scroll.ReadValue().y;

        if (wheel != 0f)
            current *= wheel > 0f ? 1f - zoomStep : 1f / (1f - zoomStep);

        return Mathf.Clamp(current, closestDistance, farthestDistance);
    }

    static bool IsWalking()
    {
        Keyboard k = Keyboard.current;
        return k.wKey.isPressed || k.aKey.isPressed || k.sKey.isPressed || k.dKey.isPressed;
    }

    // ========================================
    // CAMERA
    // ========================================

    void LateUpdate()
    {
        if (firstPersonCamera == null)
            return;

        KeepNeckBehindCamera();

        if (!IsThirdPerson && !IsWardrobe)
            return;

        Quaternion rotation = IsWardrobe
            ? Quaternion.Euler(wardrobePitch, wardrobeYaw, 0f)
            : Quaternion.Euler(pitch, yaw, 0f);
        float range = IsWardrobe ? wardrobeZoom : zoom;
        Vector3 pivot = IsWardrobe ? WardrobePivot(range) : EyePivot(range);
        Vector3 back = rotation * Vector3.back;

        float room = FreeDistance(pivot, back, range);
        Vector3 position = pivot + back * room;

        blocked = room < Mathf.Min(minimumDistance, range - 0.01f);
        Apply();

        if (IsWardrobe)
        {
            Vector3 side = rotation * Vector3.left;
            float offset = wardrobeSideOffset * range / wardrobeDistance;
            position += side * FreeDistance(position, side, offset);
        }

        ViewCamera.transform.SetPositionAndRotation(position, rotation);
    }

    // Otherwise the collar would show in first person when running and looking down
    void KeepNeckBehindCamera()
    {
        if (neck == null || player.animator == null)
            return;

        Transform body = player.animator.transform;
        float target = 0f;

        if (firstPersonCamera.enabled)
        {
            float neckZ = transform.InverseTransformPoint(neck.position).z - leanOffset;
            target = Mathf.Min(0f, player.playerCamera.localPosition.z - neckDistance - neckZ);
        }

        float next = Mathf.SmoothDamp(leanOffset, target, ref leanVelocity, 0.04f);
        body.localPosition += Vector3.forward * (next - leanOffset);
        leanOffset = next;
    }

    // 0 far away, 1 as close as possible
    float Closeness(float range) =>
        1f - Mathf.Clamp01((range - closestDistance) / 1.5f);

    // The first person camera height already follows crouching.
    // Close to the character, the camera turns around the head itself.
    Vector3 EyePivot(float range)
    {
        Vector3 pivot = player.animator != null
            ? player.animator.transform.position
            : transform.position;

        pivot.y = transform.position.y + player.playerCamera.localPosition.y;

        if (player.headBone != null)
            pivot = Vector3.Lerp(
                pivot, player.headBone.position + Vector3.up * 0.08f, Closeness(range));

        return pivot;
    }

    Vector3 WardrobePivot(float range) =>
        EyePivot(range) + Vector3.down *
        (player.playerCamera.localPosition.y * 0.42f * (1f - Closeness(range)));

    // Starts in front of the character; in tight places, picks a side with room
    float FindWardrobeYaw()
    {
        float best = 0f;
        float bestRoom = -1f;

        foreach (float turn in new[] { 180f, 145f, -145f, 110f, -110f, 70f, -70f, 35f, -35f, 0f })
        {
            float angle = transform.eulerAngles.y + turn;
            float room = FreeDistance(
                WardrobePivot(wardrobeDistance),
                Quaternion.Euler(wardrobePitch, angle, 0f) * Vector3.back, wardrobeDistance);

            if (room > bestRoom + 0.1f)
            {
                best = angle;
                bestRoom = room;
            }
        }

        return best;
    }

    // Keeps the camera from going through walls, floor and ceiling
    float FreeDistance(Vector3 origin, Vector3 direction, float range)
    {
        foreach (RaycastHit hit in Physics.SphereCastAll(
            origin, collisionRadius, direction, range,
            ~0, QueryTriggerInteraction.Ignore))
        {
            if (hit.distance > 0f && !hit.transform.IsChildOf(transform))
                range = Mathf.Min(range, hit.distance);
        }

        return range;
    }

    // ========================================
    // FACE
    // ========================================

    // Everything worn on the head: it would block the first person camera
    void FindFace()
    {
        if (outfit == null)
            return;

        foreach (var part in outfit.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            string n = part.name;

            if (n == "Thomas_Head" || n.StartsWith("Thomas_Eye") ||
                n.StartsWith("Thomas_Hair") || n.StartsWith("Thomas_Beard") ||
                n.StartsWith("Thomas_Beanie") || n.EndsWith("_HoodUp"))
                faceRenderers.Add(part);
        }
    }

    void ShowFace(bool show)
    {
        ShadowCastingMode mode = show ? ShadowCastingMode.On : ShadowCastingMode.ShadowsOnly;

        foreach (Renderer part in faceRenderers)
        {
            if (part != null && part.shadowCastingMode != mode)
                part.shadowCastingMode = mode;
        }
    }
}
