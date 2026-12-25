using UnityEngine;

namespace NothingOutside.Map
{
    /// Draw distance of the map, on the player's camera. Small things disappear first, the horizon last.
    /// The layers come from Metadata/Map.json. If you use fog, end it a little before "far".
    [ExecuteAlways]
    [DisallowMultipleComponent]
    [RequireComponent(typeof(Camera))]
    public class MapView : MonoBehaviour
    {
        [Tooltip("Grass, bushes and litter (m)")] public float detail = 38f;
        [Tooltip("Yard, fence, bushes and rocks (m)")] public float mid = 70f;
        [Tooltip("Street, houses and trees: up close (m)")] public float far = 120f;
        [Tooltip("The simple version of houses and farms (m)")] public float simple = 170f;
        [Tooltip("Single trees; farther than this the forest is drawn in blocks (m)")] public float trees = 105f;

        [Tooltip("The ground, the road and the mountain, which close the horizon (m)")] public float horizon = 700f;

        const float BuiltFor = 75f;   // field of view the simple versions were adjusted for (MapBuilder.Reference)
        float view;

        void OnEnable() => Apply();
        void LateUpdate() { if (GetComponent<Camera>().fieldOfView != view) Apply(); }
        void OnValidate() => Apply();

        public void Apply()
        {
            var cam = GetComponent<Camera>();
            var distances = new float[32];
            Set(distances, "MapDetail", detail);
            Set(distances, "MapMid", mid);
            Set(distances, "MapFar", far);

            Set(distances, "MapSimple", simple);
            // a narrow view keeps the 3D versions farther away, so the single trees have to go farther too
            view = cam.fieldOfView;
            float zoom = Mathf.Tan(BuiltFor * 0.5f * Mathf.Deg2Rad) / Mathf.Tan(view * 0.5f * Mathf.Deg2Rad);
            Set(distances, "MapTrees", trees + 66f * Mathf.Max(0f, zoom - 1f));
            Set(distances, "MapSky", horizon);

            cam.farClipPlane = Mathf.Max(far, horizon);
            cam.layerCullDistances = distances;
            cam.layerCullSpherical = true;   // turning the head does not change what is drawn
            cam.useOcclusionCulling = true;
        }

        static void Set(float[] distances, string layer, float value)
        {
            int i = LayerMask.NameToLayer(layer);
            if (i >= 0) distances[i] = value;
        }
    }
}
