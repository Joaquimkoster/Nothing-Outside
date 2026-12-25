using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace NothingOutside.EditorTools
{
    /// Ajusta sozinho tudo que entra na pasta de um personagem: qualquer Assets/<Nome> que tenha Metadata/CharacterFoundation.json (texturas pixeladas, rig Generic, loops).
    public class CharacterImport : AssetPostprocessor
    {
        public const string FoundationFile = "Metadata/CharacterFoundation.json";
        const string ClipsFile = "Metadata/Animations.json";
        const int DefaultTextureSize = 256;

        [System.Serializable] class Foundation { public Core core; }
        [System.Serializable] class Core { public int maxTextureSize; }

        /// "Assets/Kate/" para tudo que esta dentro dela; null fora das pastas de personagem.
        public static string RootOf(string path)
        {
            var p = path.Split('/'); if (p.Length < 3 || p[0] != "Assets") return null;
            string root = p[0] + "/" + p[1] + "/"; return File.Exists(root + FoundationFile) ? root : null;
        }
        static int TextureSize(string root)
        {
            int size = JsonUtility.FromJson<Foundation>(File.ReadAllText(root + FoundationFile)).core?.maxTextureSize ?? 0; return size > 0 ? size : DefaultTextureSize;
        }

        public override uint GetVersion() => 6;

        void OnPreprocessTexture()
        {
            string root = RootOf(assetPath); if (root == null || !assetPath.StartsWith(root + "Textures/")) return;
            var t = (TextureImporter)assetImporter;
            t.textureType = TextureImporterType.Default; t.sRGBTexture = true; t.filterMode = FilterMode.Point; t.mipmapEnabled = false;
            t.textureCompression = TextureImporterCompression.Uncompressed; t.wrapMode = TextureWrapMode.Clamp; t.npotScale = TextureImporterNPOTScale.None; t.maxTextureSize = TextureSize(root);
        }

        void OnPreprocessModel()
        {
            string root = RootOf(assetPath); if (root == null) return;
            var m = (ModelImporter)assetImporter; bool anim = assetPath.StartsWith(root + "Animations/");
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
        static ClipInfo Info(string root, string n)
        {
            string file = root + ClipsFile; var a = File.Exists(file) ? JsonUtility.FromJson<ClipFile>(File.ReadAllText(file)).animations.FirstOrDefault(x => x.id == n) : null;
            if (a == null) Debug.LogWarning("animacao sem registro em " + file + ": " + n);
            return a;
        }

        // o FBX traz escala em todos os ossos; so fica a dos ossos declarados (o resto e 1 com ruido)
        void OnPostprocessAnimation(GameObject model, AnimationClip clip)
        {
            string root = RootOf(assetPath); if (root == null || !assetPath.StartsWith(root + "Animations/")) return;
            var keep = Info(root, Path.GetFileNameWithoutExtension(assetPath))?.scaleBones; if (keep == null) return;
            var drop = AnimationUtility.GetCurveBindings(clip).Where(b => b.propertyName.StartsWith("m_LocalScale") && !keep.Contains(b.path.Split('/').Last())).ToArray();
            if (drop.Length > 0) AnimationUtility.SetEditorCurves(clip, drop, new AnimationCurve[drop.Length]);
        }

        void OnPreprocessAnimation()
        {
            string root = RootOf(assetPath); if (root == null || !assetPath.StartsWith(root + "Animations/")) return;
            context.DependsOnSourceAsset(root + ClipsFile);
            var m = (ModelImporter)assetImporter; string n = Path.GetFileNameWithoutExtension(assetPath);
            var fresh = m.defaultClipAnimations.Take(1).ToArray(); if (fresh.Length == 0) return;
            // eventos, mascara, curvas e outros ajustes feitos no Inspector ficam; nome, quadros e loop vem da exportacao
            var clips = m.clipAnimations.Length > 0 ? m.clipAnimations.Take(1).ToArray() : fresh; bool own = clips != fresh;
            clips[0].name = n; clips[0].takeName = fresh[0].takeName; clips[0].firstFrame = fresh[0].firstFrame; clips[0].lastFrame = fresh[0].lastFrame; clips[0].loopTime = (Info(root, n)?.loop ?? false); if (!own) clips[0].loopPose = false; m.clipAnimations = clips;
        }
    }
}
