using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

/// Menu Thomas > Montar prefab: cria materiais, Animator Controller e o prefab pronto.
public static class ThomasBuilder
{
    const string R = ThomasImport.Root;

    [MenuItem("Thomas/Montar prefab")]
    public static void Build()
    {
        var f = JsonUtility.FromJson<Foundation>(File.ReadAllText(R + "Metadata/CharacterFoundation.json")); var c = JsonUtility.FromJson<Catalog>(File.ReadAllText(R + "Metadata/ClothingCatalog.json"));
        if (f.schemaVersion != ThomasOutfit.SchemaVersion || f.buildId != c.buildId) throw new Exception("Thomas: metadados de exportacoes diferentes; rode make_unity.sh");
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
        o.sourceMeshes = go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Select(r => new ThomasOutfit.SourceMesh { renderer = r, mesh = r.sharedMesh }).ToArray();
        go.AddComponent<ThomasMoveDirection>().animator = a;
        Directory.CreateDirectory(R + "Prefabs"); PrefabUtility.SaveAsPrefabAsset(go, R + "Prefabs/Thomas.prefab"); UnityEngine.Object.DestroyImmediate(go);
        AssetDatabase.SaveAssets(); Debug.Log("Thomas: prefab pronto em " + R + "Prefabs/Thomas.prefab");
    }

    [Serializable] class Foundation { public int schemaVersion; public string buildId; public Part[] baseParts; public MaterialInfo[] materials; }
    [Serializable] class Part { public string mesh, material; }
    [Serializable] class MaterialInfo { public string name, texture; public bool alphaClip; }
    [Serializable] class Catalog { public string buildId; public ThomasOutfit.Item[] items; }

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

    [Serializable] class ClipFile { public ClipInfo[] animations; }
    [Serializable] class ClipInfo { public string id; public float naturalSpeed, direction; }
    static AnimationClip Clip(string n) => AssetDatabase.LoadAllAssetsAtPath(R + "Animations/" + n + ".fbx").OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));

    static AnimatorStateTransition Go(AnimatorState a, AnimatorState b, float dur, float exit = -1)
    {
        var t = a.AddTransition(b); t.hasFixedDuration = true; t.duration = dur; t.hasExitTime = exit >= 0; if (exit >= 0) t.exitTime = exit; return t;
    }

    // Mesmos parametros que o PlayerController ja envia: Speed, IsCrouching, IsGrounded, JumpTrigger.
    static AnimatorController Controller()
    {
        string final = R + "Animations/Thomas_Animator.controller", p = R + "Animations/Thomas_Animator_tmp.controller"; AssetDatabase.DeleteAsset(p);
        var c = AnimatorController.CreateAnimatorControllerAtPath(p);
        foreach (var f in new[] { "Speed", "MoveX", "MoveY" }) c.AddParameter(f, AnimatorControllerParameterType.Float);
        c.AddParameter("IsCrouching", AnimatorControllerParameterType.Bool);
        c.AddParameter(new AnimatorControllerParameter { name = "IsGrounded", type = AnimatorControllerParameterType.Bool, defaultBool = true });
        foreach (var f in new[] { "IsFalling", "IsLongFall" }) c.AddParameter(f, AnimatorControllerParameterType.Bool);
        c.AddParameter("JumpTrigger", AnimatorControllerParameterType.Trigger);
        var sm = c.layers[0].stateMachine;
        AnimatorState S(string n, float speed = 1) { var s = sm.AddState(n); s.motion = Clip(n); s.speed = speed; return s; }

        // velocidades do PlayerController (m/s). Cada clipe toca na velocidade em que o pe apoiado fica parado no chao: controle / naturalSpeed.
        var info = JsonUtility.FromJson<ClipFile>(File.ReadAllText(R + "Metadata/Animations.json")).animations.ToDictionary(x => x.id);
        AnimatorState Moves(string name, string idle, params (string prefix, float speed)[] sets)
        {
            var s = c.CreateBlendTreeInController(name, out var bt); bt.blendType = BlendTreeType.FreeformDirectional2D; bt.blendParameter = "MoveX"; bt.blendParameterY = "MoveY"; bt.AddChild(Clip(idle), Vector2.zero);
            foreach (var (prefix, speed) in sets) foreach (var x in info.Values.Where(x => x.naturalSpeed > 0 && x.id.StartsWith(prefix)))
            {
                float d = x.direction * Mathf.Deg2Rad; bt.AddChild(Clip(x.id), new Vector2(-Mathf.Sin(d), Mathf.Cos(d)) * speed);
                var ch = bt.children; ch[ch.Length - 1].timeScale = speed / x.naturalSpeed; bt.children = ch;
            }
            return s;
        }
        var stand = Moves("Standing", "Idle", ("Walk_", 3f), ("Run_", 5.5f));
        var crouch = Moves("Crouching", "Crouch_Idle", ("Crouch_", 1.5f));
        sm.defaultState = stand;

        var cin = S("Crouch_Enter", 1.6f); var cout = S("Crouch_Exit", 1.6f);
        Go(stand, cin, .08f).AddCondition(AnimatorConditionMode.If, 0, "IsCrouching"); Go(cin, cout, .10f).AddCondition(AnimatorConditionMode.IfNot, 0, "IsCrouching"); Go(cin, crouch, .10f, .85f);
        Go(crouch, cout, .08f).AddCondition(AnimatorConditionMode.IfNot, 0, "IsCrouching"); Go(cout, cin, .10f).AddCondition(AnimatorConditionMode.If, 0, "IsCrouching"); Go(cout, stand, .10f, .85f);

        var js = S("Jump_Start", 2f); var ja = S("Jump_Airborne"); var jl = S("Jump_Land", 1.3f);
        Go(stand, js, .05f).AddCondition(AnimatorConditionMode.If, 0, "JumpTrigger"); Go(js, ja, .08f, .9f); Go(ja, jl, .06f).AddCondition(AnimatorConditionMode.If, 0, "IsGrounded");
        var mv = Go(jl, stand, .15f, .25f); mv.AddCondition(AnimatorConditionMode.Greater, .5f, "Speed"); Go(jl, stand, .12f, .9f);
        // queda: sair de uma beirada sem pular, ou um pulo que desce demais
        var fall = S("Fall_Loop"); foreach (var from in new[] { stand, crouch, cin, cout, jl }) Go(from, fall, .20f).AddCondition(AnimatorConditionMode.If, 0, "IsFalling"); Go(ja, fall, .25f).AddCondition(AnimatorConditionMode.If, 0, "IsLongFall");
        var fc = Go(fall, crouch, .15f); fc.AddCondition(AnimatorConditionMode.If, 0, "IsGrounded"); fc.AddCondition(AnimatorConditionMode.If, 0, "IsCrouching"); Go(fall, jl, .06f).AddCondition(AnimatorConditionMode.If, 0, "IsGrounded");
        foreach (var from in new[] { jl, cout }) Go(from, js, .05f).AddCondition(AnimatorConditionMode.If, 0, "JumpTrigger");   // pular logo apos cair ou levantar
        EditorUtility.SetDirty(c); AssetDatabase.SaveAssets();
        // troca so o conteudo: o arquivo mantem a identidade e as cenas continuam ligadas
        if (File.Exists(final)) { File.Copy(p, final, true); AssetDatabase.DeleteAsset(p); AssetDatabase.ImportAsset(final, ImportAssetOptions.ForceUpdate); }
        else AssetDatabase.MoveAsset(p, final);
        return AssetDatabase.LoadAssetAtPath<AnimatorController>(final);
    }
}
