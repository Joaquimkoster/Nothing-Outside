using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

/// Menu Kate > Montar prefab: cria os materiais e o prefab pronto, e completa o Animator Controller sem refaze-lo.
public static class KateBuilder
{
    const string R = KateImport.Root;

    [MenuItem("Kate/Montar prefab")]
    public static void Build()
    {
        var f = JsonUtility.FromJson<Foundation>(File.ReadAllText(R + "Metadata/CharacterFoundation.json")); var c = JsonUtility.FromJson<Catalog>(File.ReadAllText(R + "Metadata/ClothingCatalog.json"));
        if (f.schemaVersion != KateOutfit.SchemaVersion || f.buildId != c.buildId) throw new Exception("Kate: metadados de exportacoes diferentes; rode make_unity.sh");
        var c2 = JsonUtility.FromJson<Presets>(File.ReadAllText(R + "Metadata/OutfitPresets.json")); foreach (var s in new[] { typeof(KateOutfit), typeof(KateMotion) }) if (!AssetDatabase.FindAssets("t:MonoScript " + s.Name).Any(g => AssetDatabase.LoadAssetAtPath<MonoScript>(AssetDatabase.GUIDToAssetPath(g))?.GetClass() == s)) throw new Exception("Kate: a Unity nao reconhece o script " + s.Name + "; apague a pasta Library deste projeto e tente de novo");
        var mats = Materials(f.materials.Concat(c.items.Select(i => new MaterialInfo { name = i.material, texture = i.texture }))); var ctl = Controller();
        // qual material cada malha usa: vem do catalogo, nao do nome
        var use = f.baseParts.ToDictionary(p => p.mesh, p => p.material);
        foreach (var i in c.items) { use[i.meshName] = i.material; foreach (var v in i.variants) use[v.mesh] = i.material; }
        var model = AssetDatabase.LoadAssetAtPath<GameObject>(R + "Models/Kate_Modular.fbx");
        var go = (GameObject)PrefabUtility.InstantiatePrefab(model); go.name = "Kate";
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            if (!use.TryGetValue(r.name, out var mat)) throw new Exception("Kate: malha sem registro nos metadados: " + r.name);
            r.sharedMaterial = mats[mat]; r.quality = SkinQuality.Bone4;
            r.localBounds = new Bounds(r.localBounds.center, Vector3.one * 2.5f);   // nao some da camera em primeira pessoa
        }
        var a = go.GetComponent<Animator>(); if (a == null) a = go.AddComponent<Animator>();
        a.runtimeAnimatorController = ctl; a.applyRootMotion = false; a.cullingMode = AnimatorCullingMode.AlwaysAnimate;
        var o = go.AddComponent<KateOutfit>();
        o.catalogJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/ClothingCatalog.json");
        o.presetsJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/OutfitPresets.json");
        o.appearanceJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/AppearanceCatalog.json"); o.startPreset = c2.defaultPreset; o.keepUnderwear = f.core.keepUnderwear; o.followHierarchy = f.core.followHierarchy;
        var looks = JsonUtility.FromJson<Looks>(o.appearanceJson.text).items; o.variantMaterials = looks.SelectMany(l => (l.materialVariants ?? new KateOutfit.MaterialVariant[0]).Select(v => v.material).Append(l.material)).Distinct().Select(m => new KateOutfit.NamedMaterial { name = m, material = mats[m] }).ToArray();
        o.sourceMeshes = go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Select(r => new KateOutfit.SourceMesh { renderer = r, mesh = r.sharedMesh }).ToArray();
        go.AddComponent<KateMotion>().animator = a;
        Directory.CreateDirectory(R + "Prefabs"); PrefabUtility.SaveAsPrefabAsset(go, R + "Prefabs/Kate.prefab"); UnityEngine.Object.DestroyImmediate(go);
        AssetDatabase.SaveAssets(); Debug.Log("Kate: prefab pronto em " + R + "Prefabs/Kate.prefab");
    }

    [Serializable] class Core { public bool keepUnderwear, followHierarchy; }
    [Serializable] class Looks { public KateOutfit.AppearanceItem[] items; }
    [Serializable] class Foundation { public Core core; public int schemaVersion; public string buildId; public Part[] baseParts; public MaterialInfo[] materials; }
    [Serializable] class Part { public string mesh, material; }
    [Serializable] class MaterialInfo { public string name, texture; public bool alphaClip; }
    [Serializable] class Catalog { public string buildId; public KateOutfit.Item[] items; }

    [Serializable] class Presets { public string defaultPreset; }

    static Dictionary<string, Material> Materials(IEnumerable<MaterialInfo> list)
    {
        Directory.CreateDirectory(R + "Materials"); var d = new Dictionary<string, Material>(); var sh = Shader.Find("Universal Render Pipeline/Lit");
        foreach (var i in list)
        {
            string mp = R + "Materials/" + i.name + ".mat"; var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(R + i.texture);
            if (tex == null) throw new Exception("Kate: textura ausente: " + i.texture);
            var m = AssetDatabase.LoadAssetAtPath<Material>(mp);
            if (m == null) { m = new Material(sh); AssetDatabase.CreateAsset(m, mp); }
            m.SetTexture("_BaseMap", tex); m.SetColor("_BaseColor", Color.white); m.SetFloat("_Smoothness", 0); m.SetFloat("_Metallic", 0);
            m.SetFloat("_SpecularHighlights", 0); m.EnableKeyword("_SPECULARHIGHLIGHTS_OFF"); m.SetFloat("_EnvironmentReflections", 0); m.EnableKeyword("_ENVIRONMENTREFLECTIONS_OFF");
            m.SetFloat("_Cull", i.name.StartsWith("M_Kate_Hair") ? 0 : 2);   // o cabelo e uma folha so: dos dois lados, para nao sumir visto por dentro
            if (i.alphaClip)   // recorte por alfa, sem transparencia
            { m.SetFloat("_AlphaClip", 1); m.SetFloat("_Cutoff", .5f); m.EnableKeyword("_ALPHATEST_ON"); m.SetOverrideTag("RenderType", "TransparentCutout"); m.renderQueue = 2450; }
            EditorUtility.SetDirty(m); d[i.name] = m;
        }
        return d;
    }

    static AnimationClip Clip(string n) => AssetDatabase.LoadAllAssetsAtPath(R + "Animations/" + n + ".fbx").OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview")) ?? throw new Exception("Kate: animacao ausente: " + n);

    /// O Animator do jogo e completado no lugar (KateAnimatorMerge): o que foi feito a mao fica.
    public static AnimatorController Controller(string path = R + "Animations/Kate.controller") => KateAnimatorMerge.Run(path, R + "Metadata/Animations.json", Clip);
}
