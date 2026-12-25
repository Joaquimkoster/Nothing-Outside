using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Serialization;

/// A Kate: tudo de KateModularOutfit (roupa, estado de cada peca, dependencias, aparencia) mais o que e so dela:
/// cabelo que se ajusta a gola, variacao de material, volume da roupa, objetos nos encaixes, condicoes e o estado completo para salvar.
/// Uso: outfit.ApplyPreset("Summer"); outfit.Equip("Beanie_Pom"); outfit.Unequip("Back"); outfit.SetState("Parka_Mustard", "hood", "up"); outfit.SaveState();
/// So trabalha quando algo muda; nao ha trabalho por quadro.
[ExecuteAlways, DisallowMultipleComponent]
public class KateOutfit : KateModularOutfit
{
    [Serializable] public class NamedMaterial { public string name; public Material material; }
    [Serializable] class Fit { public string id, character; public float bulkiness, lengthCm; public string[] fitShapes; public SurfaceShape[] fitFallbacks; }
    [Serializable] class FitFile { public string character; public Fit[] items; }

    [Tooltip("So no editor, fora do Play: desligar ou ligar o objeto de uma roupa vale como tirar ou vestir")] public bool followHierarchy = true;
    [Tooltip("Variante de material por parte. Sem a parte = o material padrao")] [SerializeField] List<Choice> materials = new List<Choice>();
    [SerializeField] List<KateState.Equipment> equipment = new List<KateState.Equipment>();
    [SerializeField] List<KateState.Condition> conditions = new List<KateState.Condition>();
    [HideInInspector] public NamedMaterial[] variantMaterials = new NamedMaterial[0];      // preenchido ao montar o prefab

    // Campos da versao anterior: so lidos para converter cenas e prefabs salvos com ela
    [Serializable] class OldPart { public string part, mesh; }
    [SerializeField, HideInInspector, FormerlySerializedAs("jacketZipped")] bool oldZipped = true;
    [SerializeField, HideInInspector, FormerlySerializedAs("jacketHoodUp")] bool oldHoodUp = false;
    [SerializeField, HideInInspector, FormerlySerializedAs("parts")] OldPart[] oldParts = new OldPart[0];
    [SerializeField, HideInInspector, FormerlySerializedAs("hairMaterial")] string oldHairMaterial = "";

    string character = "";
    Dictionary<string, Fit> garments = new Dictionary<string, Fit>(), hairs = new Dictionary<string, Fit>();
    readonly Dictionary<string, SkinnedMeshRenderer> found = new Dictionary<string, SkinnedMeshRenderer>();
    readonly HashSet<string> drawn = new HashSet<string>();

    /// Avisa qual encaixe mudou. Quem mostra o objeto e o jogo.
    public event Action<string> EquipmentChanged;
    /// Avisa qual condicao mudou.
    public event Action<string> ConditionChanged;

    protected override void ReadOldFields()
    {
        var c = JsonUtility.FromJson<FitFile>(catalogJson.text); character = c.character; garments = c.items.ToDictionary(i => i.id); hairs = JsonUtility.FromJson<FitFile>(appearanceJson.text).items.ToDictionary(i => i.id); found.Clear();
        Changed -= Dress; Changed += Dress;
        if (!oldZipped) PutShared("zipper", "open", Equipped); if (oldHoodUp) PutShared("hood", "up", Equipped); oldZipped = true; oldHoodUp = false;
        foreach (var p in oldParts) { string why = Choose(p.part, p.mesh, new List<string>()); if (why != "") Debug.LogWarning(name + ": " + why, this); } oldParts = new OldPart[0];
        if (!string.IsNullOrEmpty(oldHairMaterial)) { materials.RemoveAll(m => m.part == "Hair"); materials.Add(new Choice { part = "Hair", id = oldHairMaterial }); oldHairMaterial = ""; }
    }

    public string Character { get { _ = Items; return character; } }
    /// Volume somado das pecas vestidas, para regras do jogo.
    public float Bulkiness => Worn(i => garments.TryGetValue(i.id, out var f) ? f.bulkiness : 0).Sum();
    public AppearanceItem Hair => Appearance("Hair");
    IEnumerable<T> Worn<T>(Func<Item, T> get) => Items.Where(i => IsEquipped(i.id)).Select(get).ToList();

    SkinnedMeshRenderer Skin(string mesh)
    {
        if (found.TryGetValue(mesh, out var r) && r != null) return r;
        foreach (var x in GetComponentsInChildren<SkinnedMeshRenderer>(true)) found[x.name] = x; return found.TryGetValue(mesh, out r) ? r : null;
    }

    // ---------------------------------------------------------------- o que ela tem a mais para mostrar, depois de cada troca
    void Dress()
    {
        var top = Items.Where(i => IsEquipped(i.id) && !string.IsNullOrEmpty(i.fitSurface)).OrderByDescending(i => i.layer).FirstOrDefault(); string fit = "Bare";
        if (top != null) { var s = top.fitSurfaceStates.FirstOrDefault(x => { int c = x.when.IndexOf('.'); return c < 0 || GetState(top.id, x.when.Substring(0, c)) == x.when.Substring(c + 1); }); fit = s != null ? s.surface : top.fitSurface; }
        foreach (var p in Parts.ToList())
        {
            var l = Appearance(p.id); if (l == null) continue; var r = Skin(l.meshName); if (r == null) continue;
            if (hairs.TryGetValue(l.id, out var f) && f.fitShapes != null && f.fitShapes.Length > 0 && r.sharedMesh != null)
            {
                string use = f.fitShapes.Contains(fit) ? fit : f.fitFallbacks?.FirstOrDefault(x => x.surface == fit)?.shape;
                for (int i = 0; i < r.sharedMesh.blendShapeCount; i++) { string n = r.sharedMesh.GetBlendShapeName(i); n = n.Substring(n.LastIndexOf('.') + 1); if (f.fitShapes.Contains(n)) r.SetBlendShapeWeight(i, n == use ? 100 : 0); }
            }
            if (l.materialVariants.Length > 0)
            {
                string want = Colour(l, GetMaterial(p.id))?.material ?? l.material; var m = variantMaterials.FirstOrDefault(x => x.name == want)?.material; if (m != null && r.sharedMaterial != m) r.sharedMaterial = m;
            }
        }
        drawn.Clear(); foreach (var i in Items) { var r = Skin(i.meshName); if (r != null && r.gameObject.activeSelf) drawn.Add(i.meshName); }
    }

    // ---------------------------------------------------------------- material do cabelo (cor, molhado, sujo...)
    static MaterialVariant Colour(AppearanceItem l, string id) => string.IsNullOrEmpty(id) ? null : l.materialVariants.FirstOrDefault(v => string.Equals(v.id, id, StringComparison.OrdinalIgnoreCase));
    public string GetMaterial(string part) => materials.FirstOrDefault(m => m.part == part)?.id ?? "";
    /// SetMaterial("Hair", "brown"). Vazio volta ao material padrao. Recusa variante que a aparencia em uso nao tem.
    public Result SetMaterial(string part, string variant)
    {
        var l = Appearance(part); if (l == null) return Result.No("sem a parte " + part);
        var v = Colour(l, variant); if (v == null && !string.IsNullOrEmpty(variant)) return Result.No($"{l.id} nao tem a variante de material {variant}");
        materials.RemoveAll(m => m.part == part); if (v != null) materials.Add(new Choice { part = part, id = v.id }); Dress(); Touch(); return new Result();
    }

    // ---------------------------------------------------------------- encaixes e condicoes: so guardam ids e valores
    /// SetEquipment("Attach_Hand_R", "Flashlight"). Vazio solta. Recusa encaixe que nao existe no esqueleto.
    public Result SetEquipment(string point, string id)
    {
        if (string.IsNullOrEmpty(point) || !point.StartsWith("Attach_") || Point(point) == null) return Result.No("encaixe desconhecido: " + point);
        equipment.RemoveAll(e => e.point == point); if (!string.IsNullOrEmpty(id)) equipment.Add(new KateState.Equipment { point = point, id = id }); Touch(); EquipmentChanged?.Invoke(point); return new Result();
    }
    public string GetEquipment(string point) => equipment.FirstOrDefault(e => e.point == point)?.id;
    /// O encaixe, para prender o objeto nele.
    public Transform Point(string point) => GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == point);
    public void SetCondition(string id, float value) { conditions.RemoveAll(c => c.id == id); conditions.Add(new KateState.Condition { id = id, value = value }); Touch(); ConditionChanged?.Invoke(id); }
    public float GetCondition(string id) => conditions.FirstOrDefault(c => c.id == id)?.value ?? 0;

    // ---------------------------------------------------------------- salvar tudo (Save e Restore, da classe mae, guardam so roupa e aparencia)
    public KateState SaveState()
    {
        var d = Save(); if (d == null) return null;
        var s = JsonUtility.FromJson<KateState>(JsonUtility.ToJson(d)); s.character = character; s.preset = Presets.FirstOrDefault(IsWearing)?.id ?? "";
        s.materials = materials.Select(m => new Choice { part = m.part, id = m.id }).ToArray(); s.equipment = equipment.Select(e => new KateState.Equipment { point = e.point, id = e.id }).ToArray(); s.conditions = conditions.Select(c => new KateState.Condition { id = c.id, value = c.value }).ToArray(); return s;
    }

    /// Volta ao que foi salvo. O que nao existe mais e ajustado e contado em notes. Estado de outro personagem e recusado inteiro.
    public Result RestoreState(KateState s)
    {
        if (s == null) return Result.No("nada para restaurar"); s.Upgrade();
        if (!string.IsNullOrEmpty(s.character) && s.character != Character) return Result.No("o estado salvo e de " + s.character);
        var points = equipment.Select(e => e.point).Union(s.equipment.Select(e => e.point)).ToList(); var ids = conditions.Select(c => c.id).Union(s.conditions.Select(c => c.id)).ToList(); var lost = new List<string>(); if (Point("Root") == null) return Result.No("esqueleto nao encontrado");
        // antes da roupa: quem escuta Changed ja encontra tudo no lugar
        equipment.Clear(); foreach (var e in s.equipment) if (!string.IsNullOrEmpty(e.point) && e.point.StartsWith("Attach_") && Point(e.point) != null) equipment.Add(new KateState.Equipment { point = e.point, id = e.id }); else lost.Add("encaixe desconhecido: " + e.point);
        conditions = s.conditions.Select(c => new KateState.Condition { id = c.id, value = c.value }).ToList(); materials = s.materials.Select(m => new Choice { part = m.part, id = m.id }).ToList();
        var r = Restore(s); foreach (var m in materials.ToList()) if (Appearance(m.part) is not AppearanceItem l || Colour(l, m.id) == null) { materials.Remove(m); lost.Add($"material desconhecido: {m.part} {m.id}"); }
        var notes = r.notes.Concat(lost).ToList(); Touch();
        if (notes.Count > r.notes.Length) Debug.LogWarning($"{name}: estado salvo ajustado: {string.Join("; ", notes.Skip(r.notes.Length))}", this);
        foreach (var p in points) EquipmentChanged?.Invoke(p); foreach (var i in ids) ConditionChanged?.Invoke(i); r.notes = notes.ToArray(); return r;
    }

    // ---- atalhos: a peca vestida mais externa que tem ziper / capuz. Para uma peca certa, use GetState e SetState.
    string Outer(string state) => Items.Where(i => IsEquipped(i.id) && i.states.Any(s => s.id == state)).OrderByDescending(i => i.layer).FirstOrDefault()?.id;
    string Shared(string state) { string i = Outer(state) ?? Items.FirstOrDefault(x => x.states.Any(s => s.id == state))?.id; return i == null ? null : GetState(i, state); }
    void SetShared(string state, string value)
    {
        string i = Outer(state); if (i != null) SetState(i, state, value); else foreach (var x in Items.Where(x => x.states.Any(s => s.id == state)).ToList()) SetState(x.id, state, value);
    }
    public bool CanZip => Outer("zipper") != null;
    public bool CanHood => Outer("hood") != null;
    public bool jacketZipped { get => Shared("zipper") != "open"; set => SetZipped(value); }
    public bool jacketHoodUp { get => Shared("hood") == "up"; set => SetHood(value); }
    public void SetZipped(bool zipped) => SetShared("zipper", zipped ? "closed" : "open");
    public void SetHood(bool up) => SetShared("hood", up ? "up" : "down");

    /// Nome da malha em uso; vazio = sem a parte. Aceita id ou nome de malha.
    public string hair { get => Appearance("Hair")?.meshName ?? ""; set => SetAppearance("Hair", value); }
    public string eyebrows { get => Appearance("Eyebrows")?.meshName ?? ""; set => SetAppearance("Eyebrows", value); }
    public string eyes { get => Appearance("Eyes")?.meshName ?? ""; set => SetAppearance("Eyes", value); }

    // ---------------------------------------------------------------- editor
    void Touch()
    {
#if UNITY_EDITOR
        if (Application.isPlaying || !gameObject.scene.IsValid()) return;
        UnityEditor.EditorUtility.SetDirty(this); if (UnityEditor.PrefabUtility.IsPartOfPrefabInstance(this)) UnityEditor.PrefabUtility.RecordPrefabInstancePropertyModifications(this);
        UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(gameObject.scene);
#endif
    }

    void OnEnable()
    {
        if (Equipped.Count > 0) Refresh();
#if UNITY_EDITOR
        if (!Application.isPlaying) { UnityEditor.ObjectChangeEvents.changesPublished -= Edited; UnityEditor.ObjectChangeEvents.changesPublished += Edited; }
#endif
    }
#if UNITY_EDITOR
    void OnDisable() => UnityEditor.ObjectChangeEvents.changesPublished -= Edited;
    void Edited(ref UnityEditor.ObjectChangeEventStream s) { if (this && followHierarchy && !Application.isPlaying && gameObject.scene.IsValid()) FollowHierarchy(); }
#endif

    /// Le o que foi ligado, desligado ou apagado na Hierarchy e veste ou tira a peca, para o corpo voltar inteiro. O editor chama sozinho (followHierarchy).
    public void FollowHierarchy()
    {
        var off = new List<string>(); string on = null;
        foreach (var i in Items) { var r = Skin(i.meshName); bool now = r != null && r.gameObject.activeSelf; if (now == drawn.Contains(i.meshName)) continue; if (now) on = i.id; else off.Add(i.id); }
        if (on == null && off.Count == 0) return;
#if UNITY_EDITOR
        if (!Application.isPlaying) UnityEditor.Undo.RecordObject(this, "Roupa");
#endif
        foreach (var i in off) if (IsEquipped(i)) Unequip(i);
        if (on != null) { var r = Equip(on); if (!r) Debug.LogWarning(name + ": " + r.reason, this); }
        Refresh();      // uma troca recusada volta a mostrar o que esta vestido
    }
}
