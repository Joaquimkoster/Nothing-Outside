using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

/// Troca as roupas do Thomas: um item por slot, esconde o que fica por baixo e ajusta jaqueta e bolsas.
/// Uso: outfit.ApplyPreset("Summer"); outfit.Equip("Jacket_Olive"); outfit.Unequip("Back"); outfit.SetHood(true);
[ExecuteAlways]
public class ThomasOutfit : MonoBehaviour
{
    /// Versao do formato de Metadata/*.json que este script entende (ArtSource/Thomas/Scripts/tf_meta.py).
    public const int SchemaVersion = 2;

    // "when": vazio = sempre, ou zipper.open, zipper.closed, hood.up, hood.down
    [Serializable] public class Hide { public string when; public string mesh; public string[] regions; }
    [Serializable] public class Variant { public string mesh, when; }
    [Serializable] public class SurfaceState { public string when, surface; }
    [Serializable] public class SurfaceShape { public string surface, shape; }
    [Serializable] public class Slot { public string id, displayName; public int layer, menuOrder; }
    [Serializable] public class Item
    {
        public string id, displayName, category, slot, meshName, material, texture, zipperBlendShape, fitSurface;
        public int layer, triangles;
        public Variant[] variants;
        public Hide[] hides;
        public string[] incompatibleItems, requiresSlots, blendShapes, capabilities, compressesHairWhen, fitShapes;
        public SurfaceState[] fitSurfaceStates;
        public SurfaceShape[] fitFallbacks;
        public bool supportsZipper, supportsHood, defaultZipped, defaultHoodUp;
    }
    [Serializable] public class MeshRegions { public string mesh; public string[] regions; }
    [Serializable] class Catalog { public int schemaVersion; public string buildId; public Slot[] slots; public string[] headMeshes; public Item[] items; public MeshRegions[] meshRegions; }
    [Serializable] public class Preset { public string id, displayName; public string[] items; public bool jacketZipped, jacketHoodUp; }
    [Serializable] class PresetFile { public int schemaVersion; public string buildId; public Preset[] presets; }
    [Serializable] public class SaveData { public string[] items; public bool zipped, hoodUp; public string hair, beard, eyebrows, eyes; }

    public TextAsset catalogJson;
    public TextAsset presetsJson;
    [Tooltip("Conjunto usado ao iniciar")] public string startPreset = "Exploration";
    public bool jacketZipped = true;
    public bool jacketHoodUp = false;
    [Tooltip("Ligado: a cueca volta sozinha se for tirada. Desligado: ela e uma peca comum (banho, troca de roupa).")] public bool keepUnderwear = false;
    [Header("Partes da cabeca: nome da malha. Vazio = sem a parte")]
    public string hair = "Thomas_Hair";
    public string beard = "Thomas_Beard", eyebrows = "Thomas_Eyebrows", eyes = "Thomas_Eyes";
    [SerializeField] List<string> equipped = new List<string>();
    [Serializable] public class SourceMesh { public SkinnedMeshRenderer renderer; public Mesh mesh; }
    // Malhas originais: as recortadas sao temporarias e nao sobrevivem ao salvar a cena. Preenchido por Thomas > Montar prefab.
    [HideInInspector] public SourceMesh[] sourceMeshes = new SourceMesh[0];

    Dictionary<string, Item> items;
    Slot[] slots;
    HashSet<string> headMeshes;
    Dictionary<string, Preset> presets;
    Dictionary<string, string[]> regionNames;
    Dictionary<string, SkinnedMeshRenderer> renderers;
    readonly Dictionary<string, Mesh> original = new Dictionary<string, Mesh>();
    readonly Dictionary<string, Mesh> cut = new Dictionary<string, Mesh>();
    readonly Dictionary<string, string> cutKey = new Dictionary<string, string>();
    bool reported;

    public event Action Changed;
    public IReadOnlyList<string> Equipped => equipped;
    public IEnumerable<Item> Items { get { Load(); return items.Values; } }
    public IEnumerable<Preset> Presets { get { Load(); return presets.Values; } }
    /// Slots na ordem do menu.
    public IEnumerable<Slot> Slots { get { Load(); return slots.OrderBy(s => s.menuOrder); } }
    /// Alguma peca vestida tem ziper / capuz.
    public bool CanZip => Load() && equipped.Any(e => items.TryGetValue(e, out var i) && i.supportsZipper);
    public bool CanHood => Load() && equipped.Any(e => items.TryGetValue(e, out var i) && i.supportsHood);
    /// Malhas do rosto ou usadas na cabeca: tampariam a camera em primeira pessoa.
    public bool IsHeadMesh(string mesh) => Load() && headMeshes.Contains(mesh);

    void Awake() { if (equipped.Count == 0) ApplyPreset(startPreset); else Refresh(); }
    void OnEnable() { if (equipped.Count > 0) Refresh(); }

    void OnDestroy()
    {
        foreach (var kv in cut)
        {
            if (renderers != null && renderers.TryGetValue(kv.Key, out var r) && r != null && r.sharedMesh == kv.Value) r.sharedMesh = original[kv.Key];
            if (kv.Value == null) continue;
            if (Application.isPlaying) Destroy(kv.Value); else DestroyImmediate(kv.Value);
        }
        cut.Clear(); cutKey.Clear();
    }

    bool Load()
    {
        if (items != null) return true;
        if (catalogJson == null || presetsJson == null) return false;
        var c = JsonUtility.FromJson<Catalog>(catalogJson.text); var p = JsonUtility.FromJson<PresetFile>(presetsJson.text);
        if (c.schemaVersion != SchemaVersion || p.schemaVersion != SchemaVersion || c.buildId != p.buildId)
        {
            if (!reported) Debug.LogError("Thomas: ClothingCatalog.json e OutfitPresets.json sao de versoes diferentes; rode ArtSource/Thomas/Scripts/make_unity.sh", this);
            reported = true; return false;
        }
        slots = c.slots; headMeshes = new HashSet<string>(c.headMeshes);
        items = c.items.ToDictionary(i => i.id);
        regionNames = c.meshRegions.ToDictionary(m => m.mesh, m => m.regions);
        presets = p.presets.ToDictionary(x => x.id);
        renderers = GetComponentsInChildren<SkinnedMeshRenderer>(true).ToDictionary(r => r.name);
        foreach (var s in sourceMeshes) if (s.renderer != null && s.mesh != null) { original[s.renderer.name] = s.mesh; s.renderer.sharedMesh = s.mesh; }
        return true;
    }

    public void ApplyPreset(string id)
    {
        if (!Load()) return;
        if (!presets.TryGetValue(id, out var p)) { Debug.LogWarning("Thomas: conjunto desconhecido: " + id, this); return; }
        equipped = p.items.ToList(); jacketZipped = p.jacketZipped; jacketHoodUp = p.jacketHoodUp; Refresh();
    }

    public void Equip(string id)
    {
        if (!Load()) return;
        if (!items.TryGetValue(id, out var it)) { Debug.LogWarning("Thomas: item desconhecido: " + id, this); return; }
        equipped.RemoveAll(e => !items.ContainsKey(e) || items[e].slot == it.slot || it.incompatibleItems.Contains(e)); equipped.Add(id); Refresh();
    }

    /// Aceita o id do item ou o nome do slot.
    public void Unequip(string idOrSlot) { if (Load()) { equipped.RemoveAll(e => e == idOrSlot || items[e].slot == idOrSlot); Refresh(); } }
    public bool IsEquipped(string id) => equipped.Contains(id);
    public void SetZipped(bool zipped) { jacketZipped = zipped; Refresh(); }
    public void SetHood(bool up) { jacketHoodUp = up; Refresh(); }
    public SaveData Save() => new SaveData { items = equipped.ToArray(), zipped = jacketZipped, hoodUp = jacketHoodUp, hair = hair, beard = beard, eyebrows = eyebrows, eyes = eyes };
    public void Restore(SaveData d)
    {
        if (d == null || !Load()) return;
        equipped = d.items.Where(items.ContainsKey).ToList(); jacketZipped = d.zipped; jacketHoodUp = d.hoodUp;
        if (!string.IsNullOrEmpty(d.eyes)) { hair = d.hair; beard = d.beard; eyebrows = d.eyebrows; eyes = d.eyes; }   // salvamentos antigos nao tem estes campos
        Refresh();
    }

    /// Liga ao esqueleto do Thomas uma malha vinda de outro FBX (roupa, cabelo, barba) com os mesmos nomes de osso.
    /// Devolve a copia, ja filha do personagem. Para roupa, o item tambem precisa estar no catalogo.
    public SkinnedMeshRenderer AddMesh(SkinnedMeshRenderer source)
    {
        if (!Load() || source == null) return null;
        var bones = new Dictionary<string, Transform>();
        foreach (var t in GetComponentsInChildren<Transform>(true)) bones[t.name] = t;
        var missing = source.bones.Where(b => b == null || !bones.ContainsKey(b.name)).ToArray();
        if (missing.Length > 0) { Debug.LogError("Thomas: " + source.name + " usa ossos que nao existem no esqueleto", this); return null; }
        if (renderers.ContainsKey(source.name)) { Debug.LogError("Thomas: ja existe uma malha chamada " + source.name, this); return null; }
        var body = renderers["Thomas_Body"];
        var go = new GameObject(source.name); go.layer = gameObject.layer; go.transform.SetParent(body.transform.parent, false);
        go.transform.localPosition = body.transform.localPosition; go.transform.localRotation = body.transform.localRotation; go.transform.localScale = body.transform.localScale;
        var r = go.AddComponent<SkinnedMeshRenderer>();
        r.sharedMesh = source.sharedMesh; r.sharedMaterials = source.sharedMaterials; r.quality = SkinQuality.Bone4;
        r.bones = source.bones.Select(b => bones[b.name]).ToArray(); r.rootBone = source.rootBone != null && bones.TryGetValue(source.rootBone.name, out var rb) ? rb : body.rootBone;
        r.localBounds = body.localBounds; renderers[r.name] = r; Refresh();
        return r;
    }

    bool Active(string when)
    {
        switch (when)
        {
            case "zipper.open": return !jacketZipped;
            case "zipper.closed": return jacketZipped;
            case "hood.up": return jacketHoodUp;
            case "hood.down": return !jacketHoodUp;
            default: return true;   // vazio ou "always"
        }
    }

    public void Refresh()
    {
        if (!Load()) return;
        equipped.RemoveAll(e => !items.ContainsKey(e));
        if (keepUnderwear && !equipped.Any(e => items[e].slot == "Underwear"))   // opcional: nunca fica sem roupa de baixo
        {
            var first = items.Values.FirstOrDefault(i => i.slot == "Underwear");
            if (first != null) equipped.Insert(0, first.id);
        }
        var worn = equipped.Select(e => items[e]).ToList();
        var visible = new HashSet<string> { "Thomas_Body", "Thomas_Head", hair ?? "", beard ?? "", eyebrows ?? "", eyes ?? "" };
        var hide = new Dictionary<string, HashSet<string>>();
        foreach (var it in worn)
        {
            visible.Add(it.meshName);
            foreach (var v in it.variants) if (Active(v.when)) visible.Add(v.mesh);
            foreach (var h in it.hides)
            {
                if (!Active(h.when)) continue;
                if (!hide.TryGetValue(h.mesh, out var set)) hide[h.mesh] = set = new HashSet<string>();
                set.UnionWith(h.regions);
            }
        }
        visible.RemoveWhere(m => hide.TryGetValue(m, out var s) && s.Contains("*"));

        foreach (var kv in renderers)
        {
            bool on = visible.Contains(kv.Key);
            kv.Value.gameObject.SetActive(on);
            if (on && regionNames.TryGetValue(kv.Key, out var names)) CutRegions(kv.Value, names, hide.TryGetValue(kv.Key, out var h) ? h : null);
        }
        Shape(hair, "Hat_Compress", worn.Any(i => i.compressesHairWhen.Any(Active)) ? 100 : 0);

        // bolsas: uma forma de ajuste conforme a peca de cima mais externa
        var top = worn.Where(i => !string.IsNullOrEmpty(i.fitSurface)).OrderByDescending(i => i.layer).FirstOrDefault();
        string fit = "Bare";
        if (top != null) { var s = top.fitSurfaceStates.FirstOrDefault(x => Active(x.when)); fit = s != null ? s.surface : top.fitSurface; }
        foreach (var it in items.Values)
        {
            if (!string.IsNullOrEmpty(it.zipperBlendShape))
            {
                Shape(it.meshName, it.zipperBlendShape, jacketZipped ? 0 : 100);
                foreach (var v in it.variants) Shape(v.mesh, it.zipperBlendShape, jacketZipped ? 0 : 100);
            }
            if (it.fitShapes.Length == 0) continue;
            string use = it.fitShapes.Contains(fit) ? fit : it.fitFallbacks.FirstOrDefault(f => f.surface == fit)?.shape;
            foreach (var s in it.fitShapes) Shape(it.meshName, s, s == use ? 100 : 0);
        }
        Changed?.Invoke();
    }

    int ShapeIndex(string mesh, string shape)
    {
        if (string.IsNullOrEmpty(shape) || string.IsNullOrEmpty(mesh) || !renderers.TryGetValue(mesh, out var r) || r.sharedMesh == null) return -1;
        for (int i = 0; i < r.sharedMesh.blendShapeCount; i++)
        {
            string n = r.sharedMesh.GetBlendShapeName(i);
            if (n == shape || n.EndsWith("." + shape)) return i;
        }
        return -1;
    }
    bool HasShape(string mesh, string shape) => ShapeIndex(mesh, shape) >= 0;
    void Shape(string mesh, string shape, float w) { int i = ShapeIndex(mesh, shape); if (i >= 0) renderers[mesh].SetBlendShapeWeight(i, w); }

    // Remove os triangulos das regioes cobertas (sem material extra, sem draw call extra).
    void CutRegions(SkinnedMeshRenderer r, string[] names, HashSet<string> hidden)
    {
        if (!original.ContainsKey(r.name)) original[r.name] = r.sharedMesh;
        var src = original[r.name];
        string key = hidden == null ? "" : string.Join(",", hidden.OrderBy(x => x));
        if (cutKey.TryGetValue(r.name, out var old) && old == key) return;
        cutKey[r.name] = key;
        if (cut.TryGetValue(r.name, out var prev) && prev != null) { if (Application.isPlaying) Destroy(prev); else DestroyImmediate(prev); }
        cut.Remove(r.name);
        if (key == "") { r.sharedMesh = src; return; }
        var uv = new List<Vector2>(); src.GetUVs(1, uv);
        var tri = src.triangles; var keep = new List<int>(tri.Length);
        for (int i = 0; i < tri.Length; i += 3)
        {
            int id = Mathf.Clamp(Mathf.FloorToInt(uv[tri[i]].x * 16f), 0, names.Length - 1);
            if (!hidden.Contains(names[id])) { keep.Add(tri[i]); keep.Add(tri[i + 1]); keep.Add(tri[i + 2]); }
        }
        var m = Instantiate(src); m.name = src.name + " (recortado)"; m.hideFlags = HideFlags.HideAndDontSave; m.SetTriangles(keep, 0, false);
        cut[r.name] = m; r.sharedMesh = m;
    }
}
