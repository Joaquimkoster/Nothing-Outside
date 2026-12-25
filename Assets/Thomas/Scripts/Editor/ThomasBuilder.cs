using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

/// Menu Thomas > Montar prefab: cria os materiais e o prefab pronto, e completa o Animator Controller sem refaze-lo.
public static class ThomasBuilder
{
    const string R = ThomasImport.Root;

    [MenuItem("Thomas/Montar prefab")]
    public static void Build()
    {
        var f = JsonUtility.FromJson<Foundation>(File.ReadAllText(R + "Metadata/CharacterFoundation.json")); var c = JsonUtility.FromJson<Catalog>(File.ReadAllText(R + "Metadata/ClothingCatalog.json"));
        if (f.schemaVersion != ThomasOutfit.SchemaVersion || f.buildId != c.buildId) throw new Exception("Thomas: metadados de exportacoes diferentes; rode make_unity.sh");
        var c2 = JsonUtility.FromJson<Presets>(File.ReadAllText(R + "Metadata/OutfitPresets.json")); foreach (var s in new[] { typeof(ThomasOutfit), typeof(ThomasMoveDirection) }) if (!AssetDatabase.FindAssets("t:MonoScript " + s.Name).Any(g => AssetDatabase.LoadAssetAtPath<MonoScript>(AssetDatabase.GUIDToAssetPath(g))?.GetClass() == s)) throw new Exception("Thomas: a Unity nao reconhece o script " + s.Name + "; apague a pasta Library deste projeto e tente de novo");
        var mats = Materials(f.materials.Concat(c.items.Select(i => new MaterialInfo { name = i.material, texture = i.texture }))); var ctl = Controller();
        // qual material cada malha usa: vem do catalogo, nao do nome
        var use = f.baseParts.ToDictionary(p => p.mesh, p => p.material);
        foreach (var i in c.items) { use[i.meshName] = i.material; foreach (var v in i.variants) use[v.mesh] = i.material; }
        var model = AssetDatabase.LoadAssetAtPath<GameObject>(R + "Models/Thomas_Modular.fbx");
        var go = (GameObject)PrefabUtility.InstantiatePrefab(model); go.name = "Thomas";
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            if (!use.TryGetValue(r.name, out var mat)) throw new Exception("Thomas: malha sem registro nos metadados: " + r.name);
            r.sharedMaterial = mats[mat]; r.quality = SkinQuality.Bone4;
            r.localBounds = new Bounds(r.localBounds.center, Vector3.one * 2.5f);   // nao some da camera em primeira pessoa
        }
        var a = go.GetComponent<Animator>(); if (a == null) a = go.AddComponent<Animator>();
        a.runtimeAnimatorController = ctl; a.applyRootMotion = false; a.cullingMode = AnimatorCullingMode.AlwaysAnimate;
        var o = go.AddComponent<ThomasOutfit>();
        o.catalogJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/ClothingCatalog.json");
        o.presetsJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/OutfitPresets.json");
        o.appearanceJson = AssetDatabase.LoadAssetAtPath<TextAsset>(R + "Metadata/AppearanceCatalog.json"); o.startPreset = c2.defaultPreset;
        o.sourceMeshes = go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Select(r => new ThomasOutfit.SourceMesh { renderer = r, mesh = r.sharedMesh }).ToArray();
        go.AddComponent<ThomasMoveDirection>().animator = a;
        Directory.CreateDirectory(R + "Prefabs"); PrefabUtility.SaveAsPrefabAsset(go, R + "Prefabs/Thomas.prefab"); UnityEngine.Object.DestroyImmediate(go);
        AssetDatabase.SaveAssets(); Debug.Log("Thomas: prefab pronto em " + R + "Prefabs/Thomas.prefab");
    }

    [Serializable] class Foundation { public int schemaVersion; public string buildId; public Part[] baseParts; public MaterialInfo[] materials; }
    [Serializable] class Part { public string mesh, material; }
    [Serializable] class MaterialInfo { public string name, texture; public bool alphaClip; }
    [Serializable] class Catalog { public string buildId; public ThomasOutfit.Item[] items; }

    [Serializable] class Presets { public string defaultPreset; }

    static Dictionary<string, Material> Materials(IEnumerable<MaterialInfo> list)
    {
        Directory.CreateDirectory(R + "Materials"); var d = new Dictionary<string, Material>(); var sh = Shader.Find("Universal Render Pipeline/Lit");
        foreach (var i in list)
        {
            string mp = R + "Materials/" + i.name + ".mat"; var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(R + i.texture);
            if (tex == null) throw new Exception("Thomas: textura ausente: " + i.texture);
            var m = AssetDatabase.LoadAssetAtPath<Material>(mp);
            if (m == null) { m = new Material(sh); AssetDatabase.CreateAsset(m, mp); }
            m.SetTexture("_BaseMap", tex); m.SetColor("_BaseColor", Color.white); m.SetFloat("_Smoothness", 0); m.SetFloat("_Metallic", 0);
            m.SetFloat("_SpecularHighlights", 0); m.EnableKeyword("_SPECULARHIGHLIGHTS_OFF"); m.SetFloat("_EnvironmentReflections", 0); m.EnableKeyword("_ENVIRONMENTREFLECTIONS_OFF");
            if (i.alphaClip)   // recorte por alfa, sem transparencia
            { m.SetFloat("_AlphaClip", 1); m.SetFloat("_Cutoff", .5f); m.EnableKeyword("_ALPHATEST_ON"); m.SetOverrideTag("RenderType", "TransparentCutout"); m.renderQueue = 2450; }
            EditorUtility.SetDirty(m); d[i.name] = m;
        }
        return d;
    }

    static AnimationClip Clip(string n) => AssetDatabase.LoadAllAssetsAtPath(R + "Animations/" + n + ".fbx").OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview")) ?? throw new Exception("Thomas: animacao ausente: " + n);

    /// O Animator do jogo e completado no lugar (AnimatorMerge): o que foi feito a mao fica.
    public static AnimatorController Controller(string path = R + "Animations/Thomas_Animator.controller") => AnimatorMerge.Run(path, R + "Metadata/Animations.json", Clip);
}
