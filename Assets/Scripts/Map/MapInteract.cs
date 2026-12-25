using NothingOutside.Player;
using UnityEngine;

namespace NothingOutside.Map
{
    /// On the player: press the "use" key (E) to use what is in the middle of the screen (see MapDoor).
    [RequireComponent(typeof(PlayerController))]
    public class MapInteract : MonoBehaviour
    {
        [Tooltip("Reach, from the player (m)")] public float reach = 2.2f;

        readonly RaycastHit[] hits = new RaycastHit[16];
        PlayerController player;
        ThirdPersonView thirdPerson;
        MapDoor target;
        GUIStyle style;
        bool viewGiven;

        void Awake()
        {
            player = GetComponent<PlayerController>();
            thirdPerson = GetComponent<ThirdPersonView>();
        }

        void Update()
        {
            GiveMapView();
            target = Find();
            if (target != null && player.Controls.Use) target.Use();
        }

        // the third person camera is created while playing: it gets the same draw distances as the first person one
        void GiveMapView()
        {
            if (viewGiven || thirdPerson == null || thirdPerson.ViewCamera == null || player.playerCamera == null) return;
            viewGiven = true;
            if (!player.playerCamera.TryGetComponent(out MapView mine) || thirdPerson.ViewCamera.TryGetComponent(out MapView _)) return;
            var other = thirdPerson.ViewCamera.gameObject.AddComponent<MapView>();
            other.detail = mine.detail; other.mid = mine.mid; other.far = mine.far; other.simple = mine.simple; other.trees = mine.trees; other.horizon = mine.horizon;
            other.Apply();
        }

        MapDoor Find()
        {
            if (player.playerCamera == null) return null;
            var view = thirdPerson != null && thirdPerson.IsThirdPerson && thirdPerson.ViewCamera != null ? thirdPerson.ViewCamera.transform : player.playerCamera;
            float range = reach + Vector3.Distance(view.position, player.playerCamera.position);

            int count = Physics.RaycastNonAlloc(view.position, view.forward, hits, range, ~0, QueryTriggerInteraction.Ignore);
            Transform nearest = null; float best = float.MaxValue;
            for (int i = 0; i < count; i++)
            {
                if (hits[i].distance >= best || player.Owns(hits[i].transform)) continue;
                best = hits[i].distance; nearest = hits[i].transform;
            }
            return nearest != null && nearest.TryGetComponent(out MapDoor door) ? door : null;
        }

        void OnGUI()
        {
            if (target == null || Event.current.type != EventType.Repaint) return;
            style ??= new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, fontStyle = FontStyle.Bold };
            style.fontSize = Screen.height / 36;
            GUI.Label(new Rect(0, Screen.height * 0.56f, Screen.width, Screen.height / 18), target.locked ? "X" : "[ " + player.Controls.UseKey + " ]", style);
        }
    }
}
