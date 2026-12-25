using UnityEngine;
using UnityEngine.Rendering;

namespace NothingOutside.Characters
{
    /// One person in the scene: who they are and where their parts are. Knows nothing about who controls them (player or, one day, AI).
    /// The model is a child, so it can be replaced without touching the rest.
    [DisallowMultipleComponent]
    [RequireComponent(typeof(CharacterMover))]
    public class Character : MonoBehaviour
    {
        const string HeadBoneName = "Head";

        public CharacterConfig config;

        CharacterOutfit outfit;
        Animator animator;
        Transform head;
        CharacterMover mover;
        bool headHidden;

        public CharacterOutfit Outfit => outfit != null ? outfit : outfit = GetComponentInChildren<CharacterOutfit>(true);
        public Animator Animator => animator != null ? animator : animator = GetComponentInChildren<Animator>(true);
        public CharacterMover Mover => mover != null ? mover : mover = GetComponent<CharacterMover>();
        public Transform Head => head != null ? head : head = FindBone(HeadBoneName);
        public string DisplayName => config != null ? config.displayName : name;

        /// Hides only the head of this person, and only from the cameras: the shadow, the bones and the clothes stay as they are.
        public bool HeadHidden
        {
            get => headHidden;
            set
            {
                if (headHidden == value) return;
                headHidden = value;
                ShowHead();
            }
        }

        /// Puts a new person in the scene. The body can be an instance of config.prefab that already exists.
        public static Character Create(CharacterConfig config, Transform parent = null, GameObject body = null)
        {
            var root = new GameObject(config.displayName);
            root.transform.SetParent(parent, false);
            root.SetActive(false);   // everything is in place before any Awake
            if (body == null) body = Instantiate(config.prefab);
            body.name = config.prefab.name;
            body.transform.SetParent(root.transform, false);
            body.transform.SetLocalPositionAndRotation(config.bodyOffset, Quaternion.identity);
            body.SetActive(true);

            var capsule = root.AddComponent<CharacterController>();
            capsule.height = config.standingHeight;
            capsule.radius = config.radius;
            capsule.center = Vector3.up * (config.standingHeight / 2f);

            root.AddComponent<Character>().config = config;   // brings CharacterMover along
            root.SetActive(true);
            return root.GetComponent<Character>();
        }

        void OnEnable()
        {
            if (Outfit != null) Outfit.Changed += ShowHead;
        }

        void OnDisable()
        {
            if (outfit != null) outfit.Changed -= ShowHead;
        }

        void ShowHead()
        {
            if (Outfit == null) return;
            foreach (var part in outfit.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if (outfit.IsHeadMesh(part.name))
                    part.shadowCastingMode = headHidden ? ShadowCastingMode.ShadowsOnly : ShadowCastingMode.On;
        }

        Transform FindBone(string bone)
        {
            foreach (var t in GetComponentsInChildren<Transform>(true))
                if (t.name == bone) return t;
            return null;
        }
    }
}
