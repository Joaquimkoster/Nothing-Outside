using UnityEngine;

namespace NothingOutside.Characters
{
    /// Who a character is and how they move. One asset per person (Assets/Thomas/Thomas.asset, Assets/Kate/Kate.asset).
    /// Only what is decided inside Unity lives here. Clothes, outfits, hair, sockets and clips come from the Metadata of the prefab, made from ArtSource.
    [CreateAssetMenu(menuName = "Nothing Outside/Character", fileName = "Character")]
    public class CharacterConfig : ScriptableObject
    {
        [Header("Identity")]
        [Tooltip("Never changes: saved games point to it")] public string id;
        public string displayName;
        public string fullName;
        public GameObject prefab;

        // The Animator plays the clips at these speeds (blendStates in ArtSource/<name>/Metadata/animations.json): far from them, the feet slide
        [Header("Movement (m/s)")]
        public float walkSpeed = 3f;
        public float runSpeed = 5.5f;
        public float crouchSpeed = 1.5f;

        [Header("Jump")]
        [Tooltip("m")] public float jumpHeight = 0.8f;
        [Tooltip("m/s²")] public float gravity = -9.81f;

        [Header("Body (m)")]
        public float standingHeight = 1.8f;
        public float crouchingHeight = 1.1f;
        [Tooltip("m/s")] public float crouchTransitionSpeed = 3f;
        public float radius = 0.3f;
        [Tooltip("The model inside the capsule. Y undoes the skin of the CharacterController; Z keeps the head behind the first person camera")]
        public Vector3 bodyOffset = new Vector3(0f, -0.08f, -0.18f);

        [Header("Eyes: first person camera (m)")]
        public float standingEyes = 1.65f;
        public float crouchingEyes = 0.95f;
        public float eyesForward = 0.18f;
    }
}
