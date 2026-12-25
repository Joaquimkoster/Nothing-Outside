using UnityEditor;
using UnityEngine;

namespace NothingOutside.EditorTools
{
    /// Import settings of everything inside Assets/Map (pixelated textures, static models).
    public class MapImport : AssetPostprocessor
    {
        public const string Root = "Assets/Map/";

        public override uint GetVersion() => 2;

        void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(Root + "Textures/")) return;
            var t = (TextureImporter)assetImporter;
            t.textureType = TextureImporterType.Default; t.sRGBTexture = true; t.filterMode = FilterMode.Point; t.wrapMode = TextureWrapMode.Repeat;
            t.textureCompression = TextureImporterCompression.Uncompressed; t.maxTextureSize = 1024; t.anisoLevel = 1;
            // the map is seen from far away: smaller copies cost less and do not flicker; leaves and fences keep their thickness
            t.mipmapEnabled = true; t.mipMapsPreserveCoverage = t.DoesSourceTextureHaveAlpha(); t.alphaTestReferenceValue = 0.5f;
        }

        void OnPreprocessModel()
        {
            if (!assetPath.StartsWith(Root)) return;
            var m = (ModelImporter)assetImporter;
            m.animationType = ModelImporterAnimationType.None; m.importAnimation = false; m.importCameras = false; m.importLights = false;
            m.importVisibility = false; m.importBlendShapes = false; m.addCollider = false; m.isReadable = false; m.bakeAxisConversion = false;
            m.importNormals = ModelImporterNormals.Import; m.importTangents = ModelImporterTangents.None;
            m.meshCompression = ModelImporterMeshCompression.Off; m.weldVertices = true; m.meshOptimizationFlags = MeshOptimizationFlags.Everything;
            m.materialImportMode = ModelImporterMaterialImportMode.None;   // MapBuilder assigns them
        }
    }
}
