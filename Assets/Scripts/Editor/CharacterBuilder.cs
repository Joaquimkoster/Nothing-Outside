using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using NothingOutside.Characters;

namespace NothingOutside.EditorTools
{
    /// Menu Nothing Outside > Montar personagens: cria os materiais e o prefab de cada um, e completa o Animator Controller sem refaze-lo.
    /// Personagem = pasta Assets/<Nome> com Metadata/CharacterFoundation.json. Um novo entra sozinho, sem mudar este script.
    public static class CharacterBuilder
    {
        [MenuItem("Nothing Outside/Montar personagens")]
        public static void BuildAll() { foreach (var n in Names()) Build(n); }

        /// Todos os personagens do projeto.
        public static string[] Names() => AssetDatabase.GetSubFolders("Assets").Where(d => File.Exists(d + "/" + CharacterImport.FoundationFile)).Select(Path.GetFileName).ToArray();
        public static string Root(string who) => "Assets/" + who + "/";
        public static string ControllerPath(string who) => Root(who) + "Animations/" + who + ".controller";
        public static string PrefabPath(string who) => Root(who) + "Prefabs/" + who + ".prefab";

        public static void Build(string who)
        {
            string R = Root(who);
            var f = JsonUtility.FromJson<Foundation>(File.ReadAllText(R + "Metadata/CharacterFoundation.json")); var c = JsonUtility.FromJson<Catalog>(File.ReadAllText(R + "Metadata/ClothingCatalog.json"));
            if (f.schemaVersion != CharacterOutfit.SchemaVersion || f.buildId != c.buildId) throw new Exception(who + ": metadados de exportacoes diferentes; rode make_unity.sh");
            var c2 = JsonUtility.FromJson<Presets>(File.ReadAllText(R + "Metadata/OutfitPresets.json"));
            var mats = Materials(who, f.materials.Concat(c.items.Select(i => new MaterialInfo { name = i.material, texture = i.texture }))); var ctl = Controller(who);
            // qual material cada malha usa: vem do catalogo, nao do nome
            var use = f.baseParts.ToDictionary(p => p.mesh, p => p.material);
            foreach (var i in c.items) { use[i.meshName] = i.material; foreach (var v in i.variants) use[v.mesh] = i.material; }
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(R + "Models/" + who + "_Modular.fbx");
            var go = (GameObject)PrefabUtility.InstantiatePrefab(model); go.name = who;
            foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (!use.TryGetValue(r.name, out var mat)) throw new Exception(who + ": malha sem registro nos metadados: " + r.name);
                r.sharedMaterial = mats[mat]; r.quality = SkinQuality.Bone4;
                r.localBounds = new Bounds(r.localBounds.center, Vector3.one * 2.5f);   // nao some da camera em primeira pessoa
            }
            var a = go.GetComponent<Animator>(); if (a == null) a = go.AddComponent<Animator>();
            a.runtimeAnimatorController = ctl; a.applyRootMotion = false; a.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            var o = go.AddComponent<CharacterOutfit>();
            o.catalogJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/ClothingCatalog.json");
            o.presetsJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/OutfitPresets.json");
            o.appearanceJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/AppearanceCatalog.json"); o.startPreset = c2.defaultPreset; o.keepUnderwear = f.core != null && f.core.keepUnderwear; o.followHierarchy = f.core != null && f.core.followHierarchy;
            var looks = JsonUtility.FromJson<Looks>(o.appearanceJson.text).items; o.variantMaterials = looks.SelectMany(l => (l.materialVariants ?? new CharacterOutfit.MaterialVariant[0]).Select(v => v.material).Append(l.material)).Distinct().Select(m => new CharacterOutfit.NamedMaterial { name = m, material = mats[m] }).ToArray();
            o.sourceMeshes = go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Select(r => new CharacterOutfit.SourceMesh { renderer = r, mesh = r.sharedMesh }).ToArray();
            go.AddComponent<CharacterMotion>().animator = a;
            Directory.CreateDirectory(R + "Prefabs"); PrefabUtility.SaveAsPrefabAsset(go, PrefabPath(who)); UnityEngine.Object.DestroyImmediate(go);
            AssetDatabase.SaveAssets(); Debug.Log(who + ": prefab pronto em " + PrefabPath(who));
        }

        [Serializable] class Core { public bool keepUnderwear, followHierarchy; }
        [Serializable] class Looks { public CharacterOutfit.AppearanceItem[] items; }
        [Serializable] class Foundation { public Core core; public int schemaVersion; public string buildId; public Part[] baseParts; public MaterialInfo[] materials; }
        [Serializable] class Part { public string mesh, material; }
        [Serializable] class MaterialInfo { public string name, texture; public bool alphaClip, doubleSided; }
        [Serializable] class Catalog { public string buildId; public CharacterOutfit.Item[] items; }

        [Serializable] class Presets { public string defaultPreset; }

        static Dictionary<string, Material> Materials(string who, IEnumerable<MaterialInfo> list)
        {
            string R = Root(who); Directory.CreateDirectory(R + "Materials"); var d = new Dictionary<string, Material>(); var sh = Shader.Find("Universal Render Pipeline/Lit");
            foreach (var i in list)
            {
                string mp = R + "Materials/" + i.name + ".mat"; var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(R + i.texture);
                if (tex == null) throw new Exception(who + ": textura ausente: " + i.texture);
                var m = AssetDatabase.LoadAssetAtPath<Material>(mp);
                if (m == null) { m = new Material(sh); AssetDatabase.CreateAsset(m, mp); }
                m.SetTexture("_BaseMap", tex); m.SetColor("_BaseColor", Color.white); m.SetFloat("_Smoothness", 0); m.SetFloat("_Metallic", 0);
                m.SetFloat("_SpecularHighlights", 0); m.EnableKeyword("_SPECULARHIGHLIGHTS_OFF"); m.SetFloat("_EnvironmentReflections", 0); m.EnableKeyword("_ENVIRONMENTREFLECTIONS_OFF");
                m.SetFloat("_Cull", i.doubleSided ? 0 : 2);   // folha unica, como o cabelo da Kate: dos dois lados, para nao sumir vista por dentro
                if (i.alphaClip)   // recorte por alfa, sem transparencia
                { m.SetFloat("_AlphaClip", 1); m.SetFloat("_Cutoff", .5f); m.EnableKeyword("_ALPHATEST_ON"); m.SetOverrideTag("RenderType", "TransparentCutout"); m.renderQueue = 2450; }
                EditorUtility.SetDirty(m); d[i.name] = m;
            }
            return d;
        }

        static AnimationClip Clip(string who, string n) => AssetDatabase.LoadAllAssetsAtPath(Root(who) + "Animations/" + n + ".fbx").OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview")) ?? throw new Exception(who + ": animacao ausente: " + n);

        /// O Animator do jogo e completado no lugar (AnimatorMerge): o que foi feito a mao fica.
        public static AnimatorController Controller(string who, string path = null) => AnimatorMerge.Run(path ?? ControllerPath(who), Root(who) + "Metadata/Animations.json", n => Clip(who, n));
    }
}
