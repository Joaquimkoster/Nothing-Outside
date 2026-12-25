using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;
using NothingOutside.Map;
using NothingOutside.Player;

namespace NothingOutside.EditorTools
{
    /// Menu Map > Build: materials, trees, prefab, and puts the map in the scene. Run it again after exporting from Blender (ArtSource/Map/export_map.py).
    public static class MapBuilder
    {
        const string R = MapImport.Root;
        const string PrefabPath = R + "Prefabs/Map.prefab";
        const string Target = "Assets/Scenes/Prototype.unity";
        const string TreeFolder = R + "Prefabs/Trees/";
        const float Tree3D = 36f;      // metres: nearer than this a tree is 3D, farther it is a flat picture
        const float Block = 40f, BlockFrom = 62f;   // size of a block of forest, and the distance from which the block is drawn (MapView.trees must be at least BlockFrom + 40)
        const float Simple = 40f;      // metres from the edge of a house, farm...: farther than this its simple version is used
        const float Reference = 75f;   // field of view these distances were worked out for

        [Serializable] class MapFile { public Mat[] materials; public Obj[] objects; }
        [Serializable] class Mat { public string name, texture, kind; public bool twoSided; }
        [Serializable] class Obj { public string name, group, layer; public bool interactive, leaves; public Slot[] slots; }
        [Serializable] class Slot { public string material; public int triangles; }
        [Serializable] class TreeFile { public Shape[] shapes; public Tree[] items; }
        [Serializable] class Shape { public string name; public float width, bottom, height, top, u, v, du, dv; }
        [Serializable] class Tree { public string tree, name; public float x, y, z, yaw, width, height; }
        [Serializable] class UseFile { public Use[] items; }
        [Serializable] class Use { public string name; public Pair[] properties; public string this[string key] => properties.FirstOrDefault(p => p.key == key)?.value; }
        [Serializable] class Pair { public string key, value; }

        [MenuItem("Map/Build")]
        public static void Build()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) { Debug.LogWarning("Map: leave Play mode first"); return; }
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;

            var file = JsonUtility.FromJson<MapFile>(File.ReadAllText(R + "Metadata/Map.json"));
            AddLayers("MapDetail", "MapMid", "MapFar", "MapSky", "MapSimple", "MapTrees");
            BuildPrefab(file, Materials(file.materials));
            BuildScene();
            Rendering();
            BakeOcclusion();
            AssetDatabase.SaveAssets();
            Debug.Log("Map: ready in " + Target);
        }

        // ---------------------------------------- prefab

        static void BuildPrefab(MapFile file, Dictionary<string, Material> materials)
        {
            var info = file.objects.ToDictionary(o => o.name);
            var uses = JsonUtility.FromJson<UseFile>(File.ReadAllText(R + "Metadata/Interactables.json")).items.ToDictionary(u => u.name);
            var root = new GameObject("Map");
            try
            {
                foreach (string part in new[] { "House", "Yard", "Far" })
                {
                    var go = (GameObject)PrefabUtility.InstantiatePrefab(Model(part), root.transform);
                    go.name = part;
                    foreach (var r in go.GetComponentsInChildren<MeshRenderer>(true))
                    {
                        if (!info.TryGetValue(r.name, out var o)) throw new Exception("Map: object missing from Map.json: " + r.name);
                        Setup(r, o, part, materials);
                        if (uses.TryGetValue(r.name, out var use)) AddDoor(r, use);
                    }
                }
                var all = root.GetComponentsInChildren<Transform>(true);
                var chain = all.FirstOrDefault(t => t.name == "Cerca_Corrente");
                if (chain != null) foreach (var gate in all.Where(t => t.name.StartsWith("Cerca_Portao"))) gate.GetComponent<MapDoor>().hideOnOpen = chain.gameObject;
                SimpleVersions(root, info, materials);
                PlantTrees(root, info, materials);
                // nobody walks off the map: simple shapes along the foot of the hills, open where the road enters the tunnel
                var edge = (GameObject)PrefabUtility.InstantiatePrefab(Model("Collision"), root.transform); edge.name = "Edge";
                foreach (var f in edge.GetComponentsInChildren<MeshFilter>(true)) { f.gameObject.AddComponent<MeshCollider>().sharedMesh = f.sharedMesh; UnityEngine.Object.DestroyImmediate(f.GetComponent<MeshRenderer>()); UnityEngine.Object.DestroyImmediate(f); }
                Directory.CreateDirectory(R + "Prefabs");
                PrefabUtility.SaveAsPrefabAsset(root, PrefabPath);
            }
            finally { UnityEngine.Object.DestroyImmediate(root); }
        }

        // ---------------------------------------- far away, big things change to a version with one texture and only the outside

        static void SimpleVersions(GameObject root, Dictionary<string, Obj> info, Dictionary<string, Material> materials)
        {
            var near = root.GetComponentsInChildren<MeshRenderer>(true).ToDictionary(r => r.name);
            foreach (var filter in Model("Distance").GetComponentsInChildren<MeshFilter>(true))
            {
                var original = near[filter.name.Substring(0, filter.name.Length - "_Longe".Length)];
                var far = Part(original.gameObject, filter.name, filter.sharedMesh, Mathf.Max(0, LayerMask.NameToLayer("MapSimple")));
                far.transform.SetPositionAndRotation(filter.transform.position, filter.transform.rotation);
                far.sharedMaterials = Slots(far, info[filter.name]).Select(s => materials[s.material]).ToArray();
                far.shadowCastingMode = ShadowCastingMode.Off;
                GameObjectUtility.SetStaticEditorFlags(far.gameObject, StaticEditorFlags.OccludeeStatic);

                var lod = original.gameObject.AddComponent<LODGroup>();
                lod.fadeMode = LODFadeMode.CrossFade; lod.animateCrossFading = true;
                lod.SetLODs(new[] { new LOD(0.5f, new Renderer[] { original }), new LOD(0.001f, new Renderer[] { far }) });
                lod.RecalculateBounds();
                var e = original.bounds.extents; float distance = Simple + Mathf.Max(e.x, e.z);
                lod.SetLODs(new[] { new LOD(Mathf.Clamp(ScreenSize(lod) / distance, 0.002f, 0.98f), new Renderer[] { original }), new LOD(0.001f, new Renderer[] { far }) });
            }
        }

        // a LODGroup works with how much of the screen it takes: this divided by metres gives that
        static float ScreenSize(LODGroup lod) => lod.size * Mathf.Max(0.1f, QualitySettings.lodBias) / (2f * Mathf.Tan(Reference * 0.5f * Mathf.Deg2Rad));

        static GameObject Model(string part)
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(R + "Models/Map_" + part + ".fbx");
            return model != null ? model : throw new Exception("Map: missing model Map_" + part);
        }

        // ---------------------------------------- trees: 3D near, a picture far away, nothing beyond the draw distance

        static void PlantTrees(GameObject root, Dictionary<string, Obj> info, Dictionary<string, Material> materials)
        {
            var file = JsonUtility.FromJson<TreeFile>(File.ReadAllText(R + "Metadata/Trees.json"));
            Directory.CreateDirectory(TreeFolder);
            var filters = Model("Trees").GetComponentsInChildren<MeshFilter>(true).ToDictionary(f => f.name);
            var prefabs = file.shapes.ToDictionary(s => s.name, s => TreePrefab(s, filters[s.name], info[s.name], materials));

            var parent = new GameObject("Trees").transform; parent.SetParent(root.transform, false);
            foreach (var i in file.items)
            {
                var t = ((GameObject)PrefabUtility.InstantiatePrefab(prefabs[i.tree], parent)).transform;
                t.name = i.name; t.localPosition = new Vector3(i.x, i.y, i.z); t.localRotation = Quaternion.Euler(0, i.yaw, 0); t.localScale = new Vector3(i.width, i.height, i.width);
                if (i.name.StartsWith("Tree_Boundary")) UnityEngine.Object.DestroyImmediate(t.GetComponent<CapsuleCollider>());   // nobody gets there
            }
            ForestBlocks(root, file, materials["M_Arvores_Longe"]);
        }

        // Far away the pictures of all the trees of a block are one mesh: one draw instead of dozens, so the forest reaches the hills
        static void ForestBlocks(GameObject root, TreeFile file, Material material)
        {
            var pictures = file.shapes.ToDictionary(s => s.name, s => AssetDatabase.LoadAssetAtPath<Mesh>(TreeFolder + s.name.Replace("Ext_", "") + "_2D.asset"));
            string path = TreeFolder + "Blocks.asset"; AssetDatabase.DeleteAsset(path);
            var parent = new GameObject("Forest").transform; parent.SetParent(root.transform, false); int layer = Mathf.Max(0, LayerMask.NameToLayer("MapSky")); bool first = true;
            foreach (var block in file.items.GroupBy(i => (Mathf.FloorToInt(i.x / Block), Mathf.FloorToInt(i.z / Block))))
            {
                var center = new Vector3((block.Key.Item1 + 0.5f) * Block, block.Average(i => i.y), (block.Key.Item2 + 0.5f) * Block);
                var mesh = new Mesh { name = $"Block_{block.Key.Item1}_{block.Key.Item2}" };
                mesh.CombineMeshes(block.Select(i => new CombineInstance { mesh = pictures[i.tree], transform = Matrix4x4.TRS(new Vector3(i.x, i.y, i.z) - center, Quaternion.Euler(0, i.yaw, 0), new Vector3(i.width, i.height, i.width)) }).ToArray(), true, true);
                mesh.RecalculateBounds();
                if (first) AssetDatabase.CreateAsset(mesh, path); else AssetDatabase.AddObjectToAsset(mesh, path);
                first = false;

                var go = new GameObject(mesh.name) { layer = layer }; go.transform.SetParent(parent, false); go.transform.localPosition = center;
                var r = Part(go, "2D", mesh, layer); r.sharedMaterial = material; r.shadowCastingMode = ShadowCastingMode.Off;
                GameObjectUtility.SetStaticEditorFlags(r.gameObject, StaticEditorFlags.OccludeeStatic);
                var lod = go.AddComponent<LODGroup>(); lod.localReferencePoint = Vector3.zero; lod.size = Block;
                lod.SetLODs(new[] { new LOD(ScreenSize(lod) / BlockFrom, new Renderer[0]), new LOD(0.0001f, new Renderer[] { r }) });
            }
            AssetDatabase.SaveAssets();
        }

        static GameObject TreePrefab(Shape s, MeshFilter source, Obj o, Dictionary<string, Material> materials)
        {
            string name = s.name.Replace("Ext_", ""); int layer = Mathf.Max(0, LayerMask.NameToLayer("MapTrees"));
            var tree = new GameObject(name) { layer = layer };
            try
            {
                var near = Part(tree, "3D", source.sharedMesh, layer); near.sharedMaterials = Slots(near, o).Select(x => materials[x.material]).ToArray(); near.shadowCastingMode = ShadowCastingMode.On;
                var far = Part(tree, "2D", Picture(s, name), layer); far.sharedMaterial = materials["M_Arvores_Longe"]; far.shadowCastingMode = ShadowCastingMode.Off;

                var trunk = tree.AddComponent<CapsuleCollider>(); trunk.radius = 0.32f; trunk.height = 4f; trunk.center = new Vector3(0, 1.7f, 0);

                var lod = tree.AddComponent<LODGroup>();
                lod.SetLODs(new[] { new LOD(0.5f, new Renderer[] { near }), new LOD(0.01f, new Renderer[] { far }) });
                lod.RecalculateBounds();
                float screen = ScreenSize(lod);
                lod.fadeMode = LODFadeMode.CrossFade; lod.animateCrossFading = true;
                lod.SetLODs(new[] { new LOD(Mathf.Clamp(screen / Tree3D, 0.02f, 0.95f), new Renderer[] { near }), new LOD(0.0005f, new Renderer[] { far }) });
                return PrefabUtility.SaveAsPrefabAsset(tree, TreeFolder + name + ".prefab");
            }
            finally { UnityEngine.Object.DestroyImmediate(tree); }
        }

        static MeshRenderer Part(GameObject tree, string name, Mesh mesh, int layer)
        {
            var go = new GameObject(name) { layer = layer }; go.transform.SetParent(tree.transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh; var r = go.AddComponent<MeshRenderer>();
            r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off; r.motionVectorGenerationMode = MotionVectorGenerationMode.Camera;
            return r;
        }

        // two crossed cards with the picture taken from the 3D tree
        static Mesh Picture(Shape s, string name)
        {
            string path = TreeFolder + name + "_2D.asset"; var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(path); bool isNew = mesh == null;
            if (isNew) mesh = new Mesh();
            mesh.Clear(); mesh.name = name + "_2D";
            float w = s.width / 2, y0 = s.bottom, y1 = s.bottom + s.height, e = 0.002f, u0 = s.u + e, u1 = s.u + s.du - e, v0 = s.v + e, v1 = s.v + s.dv - e;
            var up = new Vector3(0, 0.8f, 0); Vector3 N(float x, float z) => (up + new Vector3(x, 0, z)).normalized;
            mesh.vertices = new[] { new Vector3(-w, y0, 0), new Vector3(w, y0, 0), new Vector3(w, y1, 0), new Vector3(-w, y1, 0), new Vector3(0, y0, -w), new Vector3(0, y0, w), new Vector3(0, y1, w), new Vector3(0, y1, -w) };
            mesh.normals = new[] { N(-1, 0), N(1, 0), N(1, 0), N(-1, 0), N(0, -1), N(0, 1), N(0, 1), N(0, -1) };
            mesh.uv = new[] { new Vector2(u0, v0), new Vector2(u1, v0), new Vector2(u1, v1), new Vector2(u0, v1), new Vector2(u0, v0), new Vector2(u1, v0), new Vector2(u1, v1), new Vector2(u0, v1) };
            mesh.triangles = new[] { 0, 2, 1, 0, 3, 2, 4, 6, 5, 4, 7, 6 }; mesh.RecalculateBounds();
            if (isNew) AssetDatabase.CreateAsset(mesh, path); else EditorUtility.SetDirty(mesh);
            return mesh;
        }

        // ---------------------------------------- doors

        // Blender (x, y, z) is Unity (-x, z, -y) and turns the other way
        static void AddDoor(MeshRenderer r, Use use)
        {
            string kind = use["interaction"], axis = use["axis"];
            if (axis == null || kind != "open" && kind != "slide" && kind != "move") return;
            var door = r.gameObject.AddComponent<MapDoor>();
            door.axis = axis == "X" ? Vector3.right : axis == "Y" ? Vector3.forward : Vector3.up;
            float Number(string key) => float.TryParse(use[key], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float v) ? v : 0;
            if (kind == "open") door.angle = axis == "Z" ? -Number("angle") : Number("angle");
            else { door.angle = 0; door.distance = axis == "Z" ? Number("distance") : -Number("distance"); }
            if (r.GetComponent<Collider>() == null) r.gameObject.AddComponent<BoxCollider>();
        }

        static void Setup(MeshRenderer r, Obj o, string part, Dictionary<string, Material> materials)
        {
            r.sharedMaterials = Slots(r, o).Select(s => materials[s.material]).ToArray();
            r.gameObject.layer = Mathf.Max(0, LayerMask.NameToLayer(o.layer));
            r.lightProbeUsage = LightProbeUsage.Off; r.reflectionProbeUsage = ReflectionProbeUsage.Off;
            r.motionVectorGenerationMode = MotionVectorGenerationMode.Camera;

            // shadows only where they are noticed; the house uses both sides so no light leaks through the walls
            bool near = o.layer == "Default" || o.layer == "MapMid";
            r.shadowCastingMode = !near ? ShadowCastingMode.Off : part == "House" ? ShadowCastingMode.TwoSided : ShadowCastingMode.On;

            if (!o.interactive)
            {
                // the ground may hide things but is never hidden: culled by mistake it would leave a hole
                var flags = r.name.StartsWith("Terrain_") ? 0 : StaticEditorFlags.OccludeeStatic;
                if (r.name.StartsWith("Terrain_") || r.name.StartsWith("Montanha_") || r.name.StartsWith("Forest_")) r.allowOcclusionWhenDynamic = false;
                if (new[] { "Paredes_", "Piso_", "Telhado", "Terrain_", "Casa_Longe", "Celeiro_1", "Celeiro_2", "Celeiro_3" }.Any(r.name.StartsWith)) flags |= StaticEditorFlags.OccluderStatic;
                GameObjectUtility.SetStaticEditorFlags(r.gameObject, flags);
            }
            AddCollider(r, o, part);
        }

        // which material each submesh uses: Map.json has them in order, the triangle count confirms it
        static Slot[] Slots(MeshRenderer r, Obj o)
        {
            var mesh = r.GetComponent<MeshFilter>().sharedMesh; var left = o.slots.ToList(); var result = new Slot[mesh.subMeshCount];
            for (int i = 0; i < result.Length; i++)
            {
                int triangles = (int)mesh.GetIndexCount(i) / 3;
                result[i] = left.OrderBy(s => Mathf.Abs(s.triangles - triangles)).FirstOrDefault();
                if (result[i] == null || Mathf.Abs(result[i].triangles - triangles) > triangles / 50) throw new Exception("Map: " + r.name + " does not match Map.json, export again");
                left.Remove(result[i]);
            }
            return result;
        }

        // Everything solid can be bumped into, except leaves and small loose things. AddDoor gives the doors theirs.
        static void AddCollider(MeshRenderer r, Obj o, string part)
        {
            string n = r.name;
            if (o.leaves || o.interactive && !n.Contains("Vidro")) return;
            if (n.EndsWith("_Vidro")) { r.gameObject.AddComponent<BoxCollider>(); return; }
            if (new[] { "Janela_", "Molduras_", "Venezianas_", "Revestimento_", "Torre_Cabos", "Marcas_", "Lixo_Espalhado", "Arbustos_", "Moitas_", "Capim_", "Grama_", "Montanha_Mata", "Forest_Distant", "Terrain_Boundary_", "Terrain_Distant_", "Road_Distant", "Boundary_Rocks", "Casa_Queimada_Cinzas" }.Any(n.StartsWith)) return;
            r.gameObject.AddComponent<MeshCollider>();
        }

        // ---------------------------------------- materials

        static Dictionary<string, Material> Materials(Mat[] list)
        {
            Directory.CreateDirectory(R + "Materials");
            var shader = Shader.Find("Universal Render Pipeline/Simple Lit");   // no reflections or highlights: cheaper, and it suits the style
            var result = new Dictionary<string, Material>();
            foreach (var i in list)
            {
                string path = R + "Materials/" + i.name + ".mat";
                var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(R + "Textures/" + i.texture + ".png");
                if (texture == null) throw new Exception("Map: missing texture " + i.texture);
                var m = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (m == null)
                {
                    m = new Material(shader); AssetDatabase.CreateAsset(m, path);
                    m.SetColor("_BaseColor", Color.white);
                }
                m.SetTexture("_BaseMap", texture);
                m.SetFloat("_SpecularHighlights", 0); m.SetColor("_SpecColor", Color.black); m.DisableKeyword("_SPECGLOSSMAP"); m.DisableKeyword("_SPECULAR_COLOR");
                m.enableInstancing = true; m.SetFloat("_Cull", i.twoSided ? 0 : 2); m.doubleSidedGI = i.twoSided;
                if (i.kind == "cutout")
                {
                    m.SetFloat("_AlphaClip", 1); m.SetFloat("_Cutoff", 0.5f); m.EnableKeyword("_ALPHATEST_ON");
                    m.SetOverrideTag("RenderType", "TransparentCutout"); m.renderQueue = (int)RenderQueue.AlphaTest;
                }
                else if (i.kind == "transparent")
                {
                    m.SetFloat("_Surface", 1); m.SetFloat("_Blend", 0); m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.SetOverrideTag("RenderType", "Transparent");
                    m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); m.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                    m.SetFloat("_SrcBlendAlpha", (float)BlendMode.One); m.SetFloat("_DstBlendAlpha", (float)BlendMode.OneMinusSrcAlpha);
                    m.SetFloat("_ZWrite", 0); m.renderQueue = (int)RenderQueue.Transparent; m.SetShaderPassEnabled("ShadowCaster", false); m.SetShaderPassEnabled("DepthOnly", false);
                }
                EditorUtility.SetDirty(m); result[i.name] = m;
            }
            return result;
        }

        // ---------------------------------------- scene

        static void BuildScene()
        {
            var scene = EditorSceneManager.OpenScene(Target, OpenSceneMode.Single);
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(PrefabPath);
            var roots = scene.GetRootGameObjects();
            // a "Map" that is not the prefab is an unfinished one
            foreach (var unfinished in roots.Where(g => g.name == "Map" && PrefabUtility.GetCorrespondingObjectFromSource(g) != prefab)) UnityEngine.Object.DestroyImmediate(unfinished);
            if (!roots.Any(g => g != null && g.name == "Map")) PrefabUtility.InstantiatePrefab(prefab, scene);

            foreach (var player in UnityEngine.Object.FindObjectsByType<PlayerController>(FindObjectsInactive.Include))
            {
                if (player.GetComponent<MapInteract>() == null) player.gameObject.AddComponent<MapInteract>();
                // the middle of the scene is inside the floor of the house: start in the entrance hall
                if (player.transform.position == Vector3.zero) player.transform.SetPositionAndRotation(new Vector3(-2.5f, 0.5f, 4.5f), Quaternion.Euler(0, 180, 0));
            }
            foreach (var cam in UnityEngine.Object.FindObjectsByType<Camera>(FindObjectsInactive.Include))
            {
                if (cam.GetComponent<MapView>() == null) cam.gameObject.AddComponent<MapView>();
                var view = cam.GetComponent<MapView>(); view.detail = 38; view.mid = 70; view.far = 120; view.simple = 170; view.trees = 105; view.horizon = 700; view.Apply();
            }
            // where the camera can be: only here the hidden parts are worked out
            foreach (var old in scene.GetRootGameObjects().Where(g => g.name == "Occlusion Areas")) UnityEngine.Object.DestroyImmediate(old);
            {
                var areas = new GameObject("Occlusion Areas");
                Area(areas, new Vector3(2, 6, 1), new Vector3(23, 13.5f, 19));
                Area(areas, new Vector3(-2.5f, -2.8f, 1.5f), new Vector3(48, 5, 40));
                Area(areas, new Vector3(0, 3.5f, 0), new Vector3(430, 13, 396));   // the player can walk anywhere outside
            }
            EditorSceneManager.MarkSceneDirty(scene); EditorSceneManager.SaveScene(scene);
        }

        static void Area(GameObject parent, Vector3 center, Vector3 size)
        {
            var go = new GameObject("Area"); go.transform.SetParent(parent.transform, false);
            var a = go.AddComponent<OcclusionArea>();
            a.center = center; a.size = size;
        }

        /// Cheap distance fog, off until you turn it on. It hides where things stop being drawn.
        [MenuItem("Map/Fog (on or off)")]
        public static void Fog()
        {
            RenderSettings.fog = !RenderSettings.fog; RenderSettings.fogMode = FogMode.Linear; RenderSettings.fogStartDistance = 35; RenderSettings.fogEndDistance = 330;
            RenderSettings.fogColor = new Color(0.47f, 0.51f, 0.53f); EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
        }

        [MenuItem("Map/Bake occlusion")]
        public static void BakeOcclusion()
        {
            StaticOcclusionCulling.smallestOccluder = 3f; StaticOcclusionCulling.smallestHole = 0.4f; StaticOcclusionCulling.backfaceThreshold = 100f;
            if (!StaticOcclusionCulling.Compute()) Debug.LogWarning("Map: occlusion was not baked");
            EditorSceneManager.SaveScene(SceneManager.GetActiveScene());
        }

        // ---------------------------------------- project settings

        static void Rendering()
        {
            if (GraphicsSettings.currentRenderPipeline is not UniversalRenderPipelineAsset rp) return;
            rp.shadowDistance = 25f; rp.shadowCascadeCount = 2;
            rp.supportsHDR = false;                    // only post-processing needs it, and the cameras do not use any
            rp.supportsCameraOpaqueTexture = false;   // an extra copy of the screen that no shader in the project uses
            var s = new SerializedObject(rp);
            s.FindProperty("m_MainLightShadowmapResolution").intValue = 1024; s.FindProperty("m_AdditionalLightsShadowmapResolution").intValue = 1024;
            s.FindProperty("m_SoftShadowQuality").intValue = 1;
            s.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(rp);

            // measured on a Vega 11 at 1600 x 900: ambient occlusion was the most expensive thing on screen, about 5 of 18 ms, so it is off.
            // To have it back: Assets/Settings/PC_Renderer > Screen Space Ambient Occlusion, and delete the SetActive line below.
            foreach (var feature in AssetDatabase.LoadAllAssetsAtPath("Assets/Settings/PC_Renderer.asset").OfType<ScriptableRendererFeature>().Where(a => a.name == "ScreenSpaceAmbientOcclusion"))
            {
                feature.SetActive(false);
                var ao = new SerializedObject(feature);
                ao.FindProperty("m_Settings.Source").intValue = 0; ao.FindProperty("m_Settings.AfterOpaque").boolValue = true; ao.FindProperty("m_Settings.Downsample").boolValue = true;
                ao.ApplyModifiedPropertiesWithoutUndo(); EditorUtility.SetDirty(feature);
            }
        }

        static void AddLayers(params string[] names)
        {
            var tags = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/TagManager.asset")[0]);
            var layers = tags.FindProperty("layers");
            foreach (string name in names)
            {
                if (LayerMask.NameToLayer(name) >= 0) continue;
                for (int i = 8; i < 32; i++)
                {
                    var slot = layers.GetArrayElementAtIndex(i);
                    if (slot.stringValue != "") continue;
                    slot.stringValue = name; break;
                }
                tags.ApplyModifiedProperties();
            }
        }
    }
}
