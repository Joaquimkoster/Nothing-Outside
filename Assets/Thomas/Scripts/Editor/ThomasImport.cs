using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

/// Ajusta sozinho tudo que entra na pasta Assets/Thomas (texturas pixeladas, rig Generic, loops).
public class ThomasImport : AssetPostprocessor
{
    public const string Root = "Assets/Thomas/";
    const string Clips = Root + "Metadata/Animations.json";

    public override uint GetVersion() => 5;

    void OnPreprocessTexture()
    {
        if (!assetPath.StartsWith(Root + "Textures/")) return;
        var t = (TextureImporter)assetImporter;
        t.textureType = TextureImporterType.Default; t.sRGBTexture = true; t.filterMode = FilterMode.Point; t.mipmapEnabled = false;
        t.textureCompression = TextureImporterCompression.Uncompressed; t.wrapMode = TextureWrapMode.Clamp; t.npotScale = TextureImporterNPOTScale.None; t.maxTextureSize = 256;
    }

    void OnPreprocessModel()
    {
        if (!assetPath.StartsWith(Root)) return;
        var m = (ModelImporter)assetImporter; bool anim = assetPath.StartsWith(Root + "Animations/");
        m.animationType = ModelImporterAnimationType.Generic; m.materialImportMode = ModelImporterMaterialImportMode.None;
        m.importCameras = false; m.importLights = false; m.importVisibility = false; m.optimizeGameObjects = false; m.addCollider = false;
        m.bakeAxisConversion = false; m.importAnimation = anim;
        m.preserveHierarchy = true;   // mesma hierarquia no personagem e nas animacoes, senao os ossos nao casam
        if (anim)
        {
            m.avatarSetup = ModelImporterAvatarSetup.NoAvatar; m.animationCompression = ModelImporterAnimationCompression.KeyframeReduction;
            m.animationRotationError = 0.1f; m.animationPositionError = 0.1f; m.animationScaleError = 0.5f; m.resampleCurves = true;
        }
        else
        {
            m.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel; m.isReadable = true; m.meshCompression = ModelImporterMeshCompression.Off;
            m.importNormals = ModelImporterNormals.Import; m.importTangents = ModelImporterTangents.None; m.importBlendShapes = true; m.importBlendShapeNormals = ModelImporterNormals.None;
            m.skinWeights = ModelImporterSkinWeights.Standard; m.weldVertices = true;
        }
    }

    [System.Serializable] class ClipFile { public ClipInfo[] animations; }
    [System.Serializable] class ClipInfo { public string id; public bool loop; public string[] scaleBones; }
    // loop e canais vem de Metadata/Animations.json; mudar o arquivo reimporta as animacoes
    static ClipInfo Info(string n)
    {
        var a = File.Exists(Clips) ? JsonUtility.FromJson<ClipFile>(File.ReadAllText(Clips)).animations.FirstOrDefault(x => x.id == n) : null;
        if (a == null) Debug.LogWarning("Thomas: animacao sem registro em " + Clips + ": " + n);
        return a;
    }

    // o FBX traz escala em todos os ossos; so fica a dos ossos declarados (o resto e 1 com ruido)
    void OnPostprocessAnimation(GameObject root, AnimationClip clip)
    {
        if (!assetPath.StartsWith(Root + "Animations/")) return;
        var keep = Info(Path.GetFileNameWithoutExtension(assetPath))?.scaleBones; if (keep == null) return;
        var drop = AnimationUtility.GetCurveBindings(clip).Where(b => b.propertyName.StartsWith("m_LocalScale") && !keep.Contains(b.path.Split('/').Last())).ToArray();
        if (drop.Length > 0) AnimationUtility.SetEditorCurves(clip, drop, new AnimationCurve[drop.Length]);
    }

    void OnPreprocessAnimation()
    {
        if (!assetPath.StartsWith(Root + "Animations/")) return;
        context.DependsOnSourceAsset(Clips);
        var m = (ModelImporter)assetImporter; string n = Path.GetFileNameWithoutExtension(assetPath);
        var fresh = m.defaultClipAnimations.Take(1).ToArray(); if (fresh.Length == 0) return;
        // eventos, mascara, curvas e outros ajustes feitos no Inspector ficam; nome, quadros e loop vem da exportacao
        var clips = m.clipAnimations.Length > 0 ? m.clipAnimations.Take(1).ToArray() : fresh; bool own = clips != fresh;
        clips[0].name = n; clips[0].takeName = fresh[0].takeName; clips[0].firstFrame = fresh[0].firstFrame; clips[0].lastFrame = fresh[0].lastFrame; clips[0].loopTime = (Info(n)?.loop ?? false); if (!own) clips[0].loopPose = false; m.clipAnimations = clips;
    }
}
