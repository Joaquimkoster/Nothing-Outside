using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

/// Troca as roupas do Thomas: um item por slot, esconde o que fica por baixo e ajusta jaqueta e bolsas.
/// Uso: outfit.ApplyPreset("Summer"); outfit.Equip("Jacket_Olive"); outfit.Unequip("Back"); outfit.SetHood(true);
[ExecuteAlways]
public class ThomasOutfit : MonoBehaviour
{
    [Serializable] public class Hide { public string state; public string mesh; public string[] regions; }
    [Serializable] public class Item
    {
        public string id, displayName, slot, meshName;
        public string[] meshVariants;
        public Hide[] hides;
        public bool defaultZipped, defaultHoodUp;
    }
    [Serializable] public class MeshRegions { public string mesh; public string[] regions; }
    [Serializable] class Catalog { public Item[] items; public MeshRegions[] meshRegions; }
    [Serializable] public class Preset { public string id, displayName; public string[] items; public bool jacketZipped, jacketHoodUp; }
    [Serializable] class PresetFile { public Preset[] presets; }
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

    const string Jacket = "Jacket_Olive";
    static readonly string[] FitShapes = { "No_Jacket", "Tank_Top", "Bare", "Hood_Down", "Hood_Up" };

    Dictionary<string, Item> items;
    Dictionary<string, Preset> presets;
    Dictionary<string, string[]> regionNames;
    Dictionary<string, SkinnedMeshRenderer> renderers;
    readonly Dictionary<string, Mesh> original = new Dictionary<string, Mesh>();
    readonly Dictionary<string, Mesh> cut = new Dictionary<string, Mesh>();
    readonly Dictionary<string, string> cutKey = new Dictionary<string, string>();

    public event Action Changed;
    public IReadOnlyList<string> Equipped => equipped;
    public IEnumerable<Item> Items { get { Load(); return items.Values; } }
    public IEnumerable<Preset> Presets { get { Load(); return presets.Values; } }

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
        var c = JsonUtility.FromJson<Catalog>(catalogJson.text);
        items = c.items.ToDictionary(i => i.id);
        regionNames = c.meshRegions.ToDictionary(m => m.mesh, m => m.regions);
        presets = JsonUtility.FromJson<PresetFile>(presetsJson.text).presets.ToDictionary(p => p.id);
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
        equipped.RemoveAll(e => items[e].slot == it.slot); equipped.Add(id); Refresh();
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

    public void Refresh()
    {
        if (!Load()) return;
        equipped.RemoveAll(e => !items.ContainsKey(e));
        if (keepUnderwear && !equipped.Any(e => items[e].slot == "Underwear")) equipped.Insert(0, "Underwear_Boxers");   // opcional: nunca fica sem roupa de baixo
        var visible = new HashSet<string> { "Thomas_Body", "Thomas_Head", hair ?? "", beard ?? "", eyebrows ?? "", eyes ?? "" };
        var hide = new Dictionary<string, HashSet<string>>();
        foreach (var it in equipped.Select(e => items[e]))
        {
            visible.Add(it.meshName);
            foreach (var h in it.hides)
            {
                if (h.state == "closed" && !jacketZipped || h.state == "open" && jacketZipped) continue;
                if (!hide.TryGetValue(h.mesh, out var set)) hide[h.mesh] = set = new HashSet<string>();
                set.UnionWith(h.regions);
            }
        }
        bool olive = equipped.Contains(Jacket);
        if (olive) visible.Add("Thomas_" + Jacket + (jacketHoodUp ? "_HoodUp" : "_HoodDown"));
        visible.RemoveWhere(m => hide.TryGetValue(m, out var s) && s.Contains("*"));

        foreach (var kv in renderers)
        {
            bool on = visible.Contains(kv.Key);
            kv.Value.gameObject.SetActive(on);
            if (on && regionNames.TryGetValue(kv.Key, out var names)) CutRegions(kv.Value, names, hide.TryGetValue(kv.Key, out var h) ? h : null);
        }
        float open = jacketZipped ? 0 : 100;
        foreach (var n in new[] { "", "_HoodDown", "_HoodUp" }) Shape("Thomas_" + Jacket + n, "Jacket_Open", open);
        Shape(hair, "Hat_Compress", equipped.Any(e => items[e].slot == "Headwear") || olive && jacketHoodUp ? 100 : 0);

        string fit = olive ? (jacketHoodUp ? "Hood_Up" : "Hood_Down")
            : equipped.Contains("Jacket_Brown") ? ""
            : equipped.Contains("TankTop_White") ? "Tank_Top"
            : equipped.Contains("Tshirt_Gray") || equipped.Contains("LongSleeve_Dark") ? "No_Jacket" : "Bare";
        foreach (var b in new[] { "Backpack_Small", "Bag_Crossbody", "Waist_Pack" })
        {
            string use = HasShape("Thomas_" + b, fit) ? fit : fit == "Bare" ? "No_Jacket" : "";
            foreach (var s in FitShapes) Shape("Thomas_" + b, s, s == use ? 100 : 0);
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
