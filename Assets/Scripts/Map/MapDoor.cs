using System.Collections;
using UnityEngine;

namespace NothingOutside.Map
{
    /// Anything that turns or slides when used: doors, gates, the hatch, the rug over it. MapBuilder fills it in from Metadata/Interactables.json.
    public class MapDoor : MonoBehaviour
    {
        [Tooltip("Axis it turns around or slides along, in its own space")] public Vector3 axis = Vector3.up;
        [Tooltip("Degrees when open (0 = it slides)")] public float angle = 95f;
        [Tooltip("Metres when open (0 = it turns)")] public float distance;
        public float seconds = 0.6f;
        public bool locked;
        [Tooltip("Disappears the first time this opens (the chain of the gate)")] public GameObject hideOnOpen;

        public bool IsOpen { get; private set; }

        static readonly Collider[] Touched = new Collider[32];

        Vector3 closedPosition;
        Quaternion closedRotation;
        float amount;
        Coroutine moving;

        void Awake()
        {
            closedPosition = transform.localPosition;
            closedRotation = transform.localRotation;
        }

        public void Use()
        {
            if (locked) return;
            IsOpen = !IsOpen;
            if (IsOpen && hideOnOpen != null) hideOnOpen.SetActive(false);
            if (moving != null) StopCoroutine(moving);
            moving = StartCoroutine(Move(IsOpen ? 1f : 0f));
        }

        IEnumerator Move(float target)
        {
            var body = GetComponent<Collider>();
            if (body != null) body.enabled = false;   // it does not push the player while it moves
            while (amount != target)
            {
                amount = Mathf.MoveTowards(amount, target, Time.deltaTime / seconds);
                float t = Mathf.SmoothStep(0f, 1f, amount);
                transform.localRotation = closedRotation * Quaternion.AngleAxis(angle * t, axis);
                transform.localPosition = closedPosition + closedRotation * axis * (distance * t);
                yield return null;
            }
            while (SomebodyInside()) yield return null;   // solid again only when nobody would be trapped in it
            if (body != null) body.enabled = true;
            moving = null;
        }

        bool SomebodyInside()
        {
            if (!TryGetComponent(out MeshFilter filter) || filter.sharedMesh == null) return false;
            var box = filter.sharedMesh.bounds;
            int count = Physics.OverlapBoxNonAlloc(transform.TransformPoint(box.center), Vector3.Scale(box.extents, transform.lossyScale), Touched, transform.rotation, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < count; i++)
                if (Touched[i] is CharacterController) return true;
            return false;
        }
    }
}
