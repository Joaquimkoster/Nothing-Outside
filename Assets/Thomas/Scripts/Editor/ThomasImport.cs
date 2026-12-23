using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

/// Ajusta sozinho tudo que entra na pasta Assets/Thomas (texturas pixeladas, rig Generic, loops).
public class ThomasImport : AssetPostprocessor
{
    public const string Root = "Assets/Thomas/";
    static readonly string[] Loops = { "Idle", "Walk_Forward", "Walk_Backward", "Run_Forward", "Crouch_Idle", "Crouch_Walk", "Jump_Airborne" };

    public override uint GetVersion() => 3;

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
            m.maxBonesPerVertex = 4; m.skinWeights = ModelImporterSkinWeights.Standard; m.weldVertices = true;
        }
    }

    [System.Serializable] class ClipFile { public ClipInfo[] animations; }
    [System.Serializable] class ClipInfo { public string id; public bool loop; }
    // animacao nova: basta estar com loop = true em Metadata/Animations.json
    static bool LoopInCatalog(string n)
    {
        string p = Root + "Metadata/Animations.json"; if (!File.Exists(p)) return false;
        return JsonUtility.FromJson<ClipFile>(File.ReadAllText(p)).animations.Any(a => a.id == n && a.loop);
    }

    void OnPreprocessAnimation()
    {
        if (!assetPath.StartsWith(Root + "Animations/")) return;
        var m = (ModelImporter)assetImporter; string n = Path.GetFileNameWithoutExtension(assetPath);
        var clips = m.defaultClipAnimations.Take(1).ToArray(); if (clips.Length == 0) return;
        clips[0].name = n; clips[0].loopTime = Loops.Contains(n) || LoopInCatalog(n); clips[0].loopPose = false; m.clipAnimations = clips;
    }
}
