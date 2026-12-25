using UnityEngine;

/// Who the player is: Thomas or Kate. Both stay under the Player and only the chosen one is active.
/// The choice and the clothes are in the Inspector of this component (Editor/PlayerCharacterEditor.cs).
[DefaultExecutionOrder(-100)]
[DisallowMultipleComponent]
[RequireComponent(typeof(PlayerController))]
public class PlayerCharacter : MonoBehaviour
{
    public enum Who { Thomas, Kate }

    [SerializeField] private Who character = Who.Thomas;
    public ThomasOutfit thomas;
    public KateOutfit kate;

    // Kate's own values, used only in Play while she is the player. Thomas uses the ones in the PlayerController.
    // Her Animator plays the clips at these speeds (blendStates in Metadata/animations.json): far from them, the feet slide
    [Tooltip("m/s")] public float kateWalkSpeed = 1.8f;
    [Tooltip("m/s")] public float kateRunSpeed = 4f;
    [Tooltip("m/s")] public float kateCrouchSpeed = 1f;
    [Tooltip("She is shorter: her first person camera is this much lower (m)")] public float kateEyesLower = 0.14f;

    private float[] original;

    public Who Character => character;

    // Before the PlayerController starts, so it already finds the right body
    void Awake() => Choose(character);

    public void Choose(Who who)
    {
        Component chosen = who == Who.Thomas ? (Component)thomas : kate;

        if (chosen == null)
        {
            Debug.LogError("PlayerCharacter: " + who + " is not assigned", this);
            return;
        }

        character = who;
        if (thomas != null) thomas.gameObject.SetActive(who == Who.Thomas);
        if (kate != null) kate.gameObject.SetActive(who == Who.Kate);

        var player = GetComponent<PlayerController>();
        player.animator = chosen.GetComponent<Animator>();
        player.animator.applyRootMotion = false;
        player.headBone = FindBone(chosen.transform, "Head");

        // The values in the PlayerController are only changed in Play, never in the scene
        if (Application.isPlaying)
            Adjust(player, who == Who.Kate);
    }

    void Adjust(PlayerController player, bool forKate)
    {
        if (forKate == (original != null))
            return;

        if (forKate)
        {
            original = new[] { player.walkSpeed, player.runSpeed, player.crouchSpeed, player.standingCameraHeight, player.crouchingCameraHeight };
            player.walkSpeed = kateWalkSpeed;
            player.runSpeed = kateRunSpeed;
            player.crouchSpeed = kateCrouchSpeed;
            player.standingCameraHeight -= kateEyesLower;
            player.crouchingCameraHeight -= kateEyesLower;
        }
        else
        {
            player.walkSpeed = original[0];
            player.runSpeed = original[1];
            player.crouchSpeed = original[2];
            player.standingCameraHeight = original[3];
            player.crouchingCameraHeight = original[4];
            original = null;
        }
    }

    static Transform FindBone(Transform body, string bone)
    {
        foreach (Transform t in body.GetComponentsInChildren<Transform>(true))
        {
            if (t.name == bone)
                return t;
        }

        return null;
    }
}
