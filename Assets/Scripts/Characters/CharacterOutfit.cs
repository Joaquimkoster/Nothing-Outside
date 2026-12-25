using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace NothingOutside.Characters
{
    /// Personagem modular: roupas, estado de cada peca (ziper, capuz...), cabelo, barba e outras partes. Serve a qualquer personagem:
    /// nao conhece nenhum pelo nome, tudo vem dos tres arquivos de Metadata do prefab, e cada copia na cena guarda o proprio estado.
    /// Cor do cabelo, encaixes, condicoes, salvar tudo e atalhos ficam em CharacterOutfit.Extras.cs.
    ///
    /// Toda troca e uma operacao unica: calcula a roupa final (WardrobeRules), recusa ou aplica inteira, e so entao avisa uma vez em Changed.
    /// O estado de cada peca e guardado pelo id dela e continua guardado quando a peca sai: ao vestir de novo, volta como estava.
    /// Um conjunto pronto (ApplyPreset) define o estado das pecas que ele veste e nao mexe no das outras.
    /// Uso: outfit.ApplyPreset("Summer"); outfit.Equip("Belt_Woven"); outfit.Unequip("Back"); outfit.SetState("Parka_Mustard", "hood", "up");
    [ExecuteAlways, DisallowMultipleComponent]
    public partial class CharacterOutfit : MonoBehaviour
    {
        /// Versao do formato de Metadata/*.json e de SaveData que este script entende (Tools/CharacterPipeline/meta.py).
        public const int SchemaVersion = 3;

        // ---------------------------------------------------------------- formato dos arquivos
        // "when": vazio = sempre, ou estado.valor da propria peca (zipper.open, hood.up...)
        [Serializable] public class Hide { public string when; public string mesh; public string[] regions; }
        [Serializable] public class HideRule { public string target, when; public string[] regions; }
        [Serializable] public class Variant { public string mesh, when; }
        [Serializable] public class SurfaceState { public string when, surface; }
        [Serializable] public class SurfaceShape { public string surface, shape; }
        [Serializable] public class Slot { public string id, displayName; public int layer, menuOrder; public bool keepable; }
        [Serializable] public class ShapeWeight { public string shape; public float weight; }
        [Serializable] public class StateValue { public string id, displayName; public ShapeWeight[] shapes; }
        [Serializable] public class State { public string id, displayName, @default; public StateValue[] values; }
        /// Basta uma das opcoes. onLoss: "unequip" = sai junto quando perde o apoio, "reject" = impede a troca.
        [Serializable] public class Rule { public string[] anyOf; public string onLoss; }
        [Serializable] public class Item
        {
            public string id, displayName, category, slot, meshName, material, texture, zipperBlendShape, fitSurface, onConflict;
            public int layer, triangles;
            public Variant[] variants;
            public Hide[] hides;
            public HideRule[] hideRules;
            public State[] states;
            public Rule[] requires;
            public string[] incompatible, visibleWith, incompatibleItems, requiresSlots, blendShapes, capabilities, compressesHairWhen, fitShapes;
            public SurfaceState[] fitSurfaceStates;
            public SurfaceShape[] fitFallbacks;
            public bool supportsZipper, supportsHood, defaultZipped, defaultHoodUp, onHead;
        }
        [Serializable] public class MeshRegions { public string mesh; public string[] regions; }
        [Serializable] class Catalog { public int schemaVersion; public string buildId; public Slot[] slots; public string[] headMeshes; public Item[] items; public MeshRegions[] meshRegions; }
        /// Estado de uma peca: peca, estado, valor.
        [Serializable] public class ItemState { public string item, state, value; }
        [Serializable] public class Preset { public string id, displayName; public string[] items; public ItemState[] states; public bool jacketZipped, jacketHoodUp; }
        [Serializable] class PresetFile { public int schemaVersion; public string buildId; public Preset[] presets; }

        [Serializable] public class Part { public string id, displayName, defaultItem; public int menuOrder; public bool optional; }
        [Serializable] public class HiddenBy { public string target, when; }
        [Serializable] public class MaterialVariant { public string id, displayName, material; }
        /// Cabelo, barba, sobrancelhas, olhos... style, length, growthStage, materialVariants e effects so descrevem: nada no jogo os usa ainda.
        [Serializable] public class AppearanceItem
        {
            public string id, displayName, part, meshName, material, style, length;
            public int growthStage = -1, triangles;
            public string[] formerMeshes, blendShapes, compressionShapes, compatibleAccessories, effects;
            public HiddenBy[] hiddenBy;
            public MaterialVariant[] materialVariants;
        }
        [Serializable] class AppearanceFile { public int schemaVersion; public string buildId, bodyMesh; public string[] fixedMeshes; public Part[] parts; public AppearanceItem[] items; }
        /// Escolha de uma parte: id da aparencia; vazio = sem a parte.
        [Serializable] public class Choice { public string part, id; }

        /// O que e salvo. version 0 (sem o campo) = formato antigo: ziper e capuz globais e nomes de malha. Restore converte.
        /// zipped, hoodUp, hair, beard, eyebrows e eyes continuam sendo escritos para quem ainda le o formato antigo.
        [Serializable] public class SaveData { public int version; public string[] items; public ItemState[] states; public Choice[] appearance; public bool zipped, hoodUp; public string hair, beard, eyebrows, eyes; }

        /// Resposta de uma troca. Pode ser usada direto em um if.
        public class Result
        {
            public bool ok = true; public string reason = "";
            /// Pecas que entraram e sairam, incluindo as que cairam por dependencia.
            public string[] added = new string[0], removed = new string[0];
            /// O que Restore precisou ajustar.
            public string[] notes = new string[0];
            public static Result No(string why) => new Result { ok = false, reason = why };
            public static implicit operator bool(Result r) => r != null && r.ok;
        }

        // ---------------------------------------------------------------- campos do prefab
        public TextAsset catalogJson;
        public TextAsset presetsJson;
        public TextAsset appearanceJson;
        [Tooltip("Conjunto usado ao iniciar")] public string startPreset = "";
        [Tooltip("Ligado: a peca dos slots marcados com keepable (roupa de baixo) volta sozinha se for tirada. Desligado: e uma peca comum (banho, troca de roupa).")] public bool keepUnderwear = false;
        [SerializeField] List<string> equipped = new List<string>();
        [Tooltip("Estados diferentes do padrao, por peca. Continuam guardados quando a peca sai.")] [SerializeField] List<ItemState> states = new List<ItemState>();
        [Tooltip("Partes diferentes do padrao. Id vazio = sem a parte.")] [SerializeField] List<Choice> appearance = new List<Choice>();
        [Serializable] public class SourceMesh { public SkinnedMeshRenderer renderer; public Mesh mesh; }
        // Malhas originais: as recortadas sao temporarias e nao sobrevivem ao salvar a cena. Preenchido ao montar o prefab.
        [HideInInspector] public SourceMesh[] sourceMeshes = new SourceMesh[0];

        Dictionary<string, Item> items;
        Slot[] slots;
        HashSet<string> headMeshes, points;
        Dictionary<string, Preset> presets;
        Dictionary<string, string[]> regionNames;
        Dictionary<string, SkinnedMeshRenderer> renderers;
        Part[] parts;
        Dictionary<string, AppearanceItem> looks;
        string[] fixedMeshes;
        string bodyMesh;
        readonly Dictionary<string, Mesh> original = new Dictionary<string, Mesh>();
        readonly Dictionary<string, Mesh> cut = new Dictionary<string, Mesh>();
        readonly Dictionary<string, string> cutKey = new Dictionary<string, string>();
        bool reported, telling, again, quiet;

        /// Avisado uma vez por operacao, sempre depois que a roupa final ja esta aplicada.
        public event Action Changed;
        public IReadOnlyList<string> Equipped => equipped;
        public IEnumerable<Item> Items => Load() ? items.Values : Enumerable.Empty<Item>();
        public IEnumerable<Preset> Presets => Load() ? presets.Values : Enumerable.Empty<Preset>();
        /// Slots na ordem do menu.
        public IEnumerable<Slot> Slots => Load() ? slots.OrderBy(s => s.menuOrder) : Enumerable.Empty<Slot>();
        /// Partes da aparencia, na ordem do menu.
        public IEnumerable<Part> Parts => Load() ? parts.OrderBy(p => p.menuOrder) : Enumerable.Empty<Part>();
        public IEnumerable<AppearanceItem> AppearanceItems(string part) => Load() ? looks.Values.Where(l => l.part == part) : Enumerable.Empty<AppearanceItem>();
        /// Malhas do rosto ou usadas na cabeca: tampariam a camera em primeira pessoa.
        public bool IsHeadMesh(string mesh) => Load() && headMeshes.Contains(mesh);

        void Awake() { if (equipped.Count == 0 && !string.IsNullOrEmpty(startPreset)) { quiet = true; ApplyPreset(startPreset); quiet = false; } else Refresh(); }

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

        static T[] Some<T>(T[] a) => a ?? new T[0];
        static void Clean(Item i)
        {
            i.variants = Some(i.variants); i.hides = Some(i.hides); i.hideRules = Some(i.hideRules); i.states = Some(i.states); i.requires = Some(i.requires); i.incompatible = Some(i.incompatible); i.visibleWith = Some(i.visibleWith);
            i.incompatibleItems = Some(i.incompatibleItems); i.requiresSlots = Some(i.requiresSlots); i.blendShapes = Some(i.blendShapes); i.capabilities = Some(i.capabilities); i.compressesHairWhen = Some(i.compressesHairWhen);
            i.fitShapes = Some(i.fitShapes); i.fitSurfaceStates = Some(i.fitSurfaceStates); i.fitFallbacks = Some(i.fitFallbacks);
            foreach (var s in i.states) { s.values = Some(s.values); foreach (var v in s.values) v.shapes = Some(v.shapes); }
        }
        static void Clean(AppearanceItem l)
        {
            l.formerMeshes = Some(l.formerMeshes); l.blendShapes = Some(l.blendShapes); l.compressionShapes = Some(l.compressionShapes); l.compatibleAccessories = Some(l.compatibleAccessories);
            l.effects = Some(l.effects); l.hiddenBy = Some(l.hiddenBy); l.materialVariants = Some(l.materialVariants);
        }

        bool Load()
        {
            if (items != null) return true;
            if (catalogJson == null || presetsJson == null || appearanceJson == null) return false;
            var c = JsonUtility.FromJson<Catalog>(catalogJson.text); var p = JsonUtility.FromJson<PresetFile>(presetsJson.text); var a = JsonUtility.FromJson<AppearanceFile>(appearanceJson.text);
            if (c.schemaVersion != SchemaVersion || p.schemaVersion != SchemaVersion || a.schemaVersion != SchemaVersion || c.buildId != p.buildId || c.buildId != a.buildId)
            {
                if (!reported) Debug.LogError(name + ": os arquivos de Metadata sao de versoes diferentes entre si ou do script; rode de novo a exportacao do personagem (make_unity.sh)", this);
                reported = true; return false;
            }
            slots = c.slots; headMeshes = new HashSet<string>(c.headMeshes);
            foreach (var i in c.items) Clean(i); foreach (var l in a.items) Clean(l); foreach (var x in p.presets) { x.items = Some(x.items); x.states = Some(x.states); }
            regionNames = c.meshRegions.ToDictionary(m => m.mesh, m => m.regions);
            presets = p.presets.ToDictionary(x => x.id); parts = a.parts; looks = a.items.ToDictionary(l => l.id); fixedMeshes = a.fixedMeshes; bodyMesh = a.bodyMesh;
            renderers = GetComponentsInChildren<SkinnedMeshRenderer>(true).ToDictionary(r => r.name);
            points = new HashSet<string>(GetComponentsInChildren<Transform>(true).Select(t => t.name).Where(n => n.StartsWith("Attach_")));
            foreach (var s in sourceMeshes) if (s.renderer != null && s.mesh != null) { original[s.renderer.name] = s.mesh; s.renderer.sharedMesh = s.mesh; }
            items = c.items.ToDictionary(i => i.id);
            var lost = fixedMeshes.Concat(looks.Values.Select(l => l.meshName)).Concat(items.Values.SelectMany(i => i.variants.Select(v => v.mesh).Append(i.meshName))).Where(m => !renderers.ContainsKey(m)).ToArray();
            if (lost.Length > 0) Debug.LogError(name + ": o catalogo cita malhas que nao existem no modelo: " + string.Join(", ", lost), this);
            ReadExtras(); return true;
        }

        // ---------------------------------------------------------------- roupa
        List<string> Worn() => WardrobeRules.Repair(items, equipped, points);
        List<AppearanceItem> ChosenLooks() => parts.Select(p => Appearance(p.id)).Where(l => l != null).ToList();

        /// Veste a peca. Sai o que ocupa o mesmo slot ou nao combina com ela, e o que dependia do que saiu. Recusa se faltar algo de que ela precisa.
        public Result Equip(string id)
        {
            if (!Load()) return Result.No("catalogo nao carregado");
            if (id == null || !items.ContainsKey(id)) { Debug.LogWarning(name + ": item desconhecido: " + id, this); return Result.No("peca desconhecida: " + id); }
            string why = WardrobeRules.Equip(items, Worn(), id, points, ChosenLooks(), out var next); return why == "" ? Commit(next) : Result.No(why);
        }

        /// Aceita o id do item ou o nome do slot.
        public Result Unequip(string idOrSlot)
        {
            if (!Load()) return Result.No("catalogo nao carregado");
            string why = WardrobeRules.Unequip(items, Worn(), idOrSlot, points, out var next); return why == "" ? Commit(next) : Result.No(why);
        }

        /// Troca a roupa inteira de uma vez. Recusa tudo, sem mudar nada, se o conjunto nao valer.
        public Result Wear(IEnumerable<string> ids, IEnumerable<ItemState> newStates = null)
        {
            if (!Load()) return Result.No("catalogo nao carregado");
            var list = ids.ToList(); var set = (newStates ?? Enumerable.Empty<ItemState>()).ToList(); var E = WardrobeRules.Problems(items, list, points, ChosenLooks());
            E.AddRange(set.Where(s => Known(s) == null).Select(s => $"{s.item} nao tem o estado {s.state}.{s.value}"));
            if (E.Count > 0) return Result.No(string.Join("; ", E));
            foreach (var s in set) Put(s.item, s.state, s.value); return Commit(list);
        }

        public Result ApplyPreset(string id)
        {
            if (!Load()) return Result.No("catalogo nao carregado");
            if (id == null || !presets.TryGetValue(id, out var p)) { Debug.LogWarning(name + ": conjunto desconhecido: " + id, this); return Result.No("conjunto desconhecido: " + id); }
            // as pecas do conjunto ficam no estado que ele pede, ou no padrao; as outras nao mudam
            var want = p.items.Where(items.ContainsKey).SelectMany(i => items[i].states.Select(s => p.states.FirstOrDefault(x => x.item == i && x.state == s.id) ?? new ItemState { item = i, state = s.id, value = s.@default }));
            var r = Wear(p.items, want.ToList()); if (!r) Debug.LogWarning($"{name}: conjunto {id} recusado: {r.reason}", this); return r;
        }

        public bool IsEquipped(string id) => equipped.Contains(id);
        public Preset FindPreset(string id) => Load() && id != null && presets.TryGetValue(id, out var p) ? p : null;
        /// Veste exatamente este conjunto, com cada peca no estado que ele pede.
        public bool IsWearing(Preset p) => Load() && equipped.Count == p.items.Length && p.items.All(equipped.Contains) &&
            p.items.All(i => items[i].states.All(s => GetState(i, s.id) == (p.states.FirstOrDefault(x => x.item == i && x.state == s.id)?.value ?? s.@default)));

        // ---------------------------------------------------------------- estado de cada peca
        StateValue Known(ItemState s) => s.item != null && items.TryGetValue(s.item, out var i) ? i.states.FirstOrDefault(x => x.id == s.state)?.values.FirstOrDefault(v => v.id == s.value) : null;
        void Put(string item, string state, string value)
        {
            states.RemoveAll(s => s.item == item && s.state == state);
            if (items[item].states.First(s => s.id == state).@default != value) states.Add(new ItemState { item = item, state = state, value = value });
        }

        /// Estados que a peca tem. Vazio: nao tem nenhum.
        public IReadOnlyList<State> StatesOf(string item) => Load() && item != null && items.TryGetValue(item, out var i) ? i.states : new State[0];
        /// Valor atual ("open", "up"...), vestida ou nao; null se a peca nao tem esse estado.
        public string GetState(string item, string state)
        {
            var s = StatesOf(item).FirstOrDefault(x => x.id == state); if (s == null) return null;
            var own = states.FirstOrDefault(x => x.item == item && x.state == state); return own != null && Known(own) != null ? own.value : s.@default;
        }
        /// SetState("Parka_Mustard", "hood", "up"). So muda esta peca. Recusa estado ou valor que ela nao tem. Fora do corpo, fica guardado.
        public Result SetState(string item, string state, string value)
        {
            if (!Load()) return Result.No("catalogo nao carregado");
            if (Known(new ItemState { item = item, state = state, value = value }) == null) return Result.No($"{item} nao tem o estado {state}.{value}");
            Put(item, state, value); return Commit(Worn());
        }
        /// Formato antigo, um valor para "a jaqueta": vale para as pecas vestidas que tem o estado ou, sem nenhuma, para todas do catalogo.
        void PutShared(string state, string value, IEnumerable<string> worn)
        {
            var all = items.Values.Where(i => i.states.Any(s => s.id == state && s.values.Any(v => v.id == value))).ToList(); var on = all.Where(i => worn.Contains(i.id)).ToList();
            foreach (var i in on.Count > 0 ? on : all) Put(i.id, state, value);
        }

        // ---------------------------------------------------------------- cabelo, barba e outras partes
        AppearanceItem FindLook(string part, string any) => string.IsNullOrEmpty(any) ? null : looks.TryGetValue(any, out var l) && l.part == part ? l
            : looks.Values.FirstOrDefault(x => x.part == part && x.meshName == any) ?? looks.Values.FirstOrDefault(x => x.part == part && x.formerMeshes.Contains(any));
        AppearanceItem Default(Part p) => looks.TryGetValue(p.defaultItem, out var d) && renderers.ContainsKey(d.meshName) ? d : null;

        /// O que esta em uso; null = sem a parte. Um id que nao existe mais, ou sem malha no modelo, vira o padrao da parte.
        public AppearanceItem Appearance(string part)
        {
            if (!Load()) return null;
            var p = parts.FirstOrDefault(x => x.id == part); if (p == null) return null;
            var own = appearance.FirstOrDefault(c => c.part == part); if (own == null) return Default(p);
            if (string.IsNullOrEmpty(own.id)) return p.optional ? null : Default(p);
            var l = FindLook(part, own.id); return l != null && renderers.ContainsKey(l.meshName) ? l : Default(p);
        }

        /// SetAppearance("Hair", "kate_hair_default"). Vazio tira a parte, se ela for opcional. Aceita tambem o nome da malha (formato antigo).
        public Result SetAppearance(string part, string idOrMesh)
        {
            string why = Choose(part, idOrMesh, Load() ? Worn() : null); return why == "" ? Commit(Worn()) : Result.No(why);
        }
        string Choose(string part, string idOrMesh, List<string> worn)
        {
            if (!Load()) return "catalogo nao carregado";
            var p = parts.FirstOrDefault(x => x.id == part); if (p == null) return "parte desconhecida: " + part;
            if (string.IsNullOrEmpty(idOrMesh)) { if (!p.optional) return part + " nao pode ficar vazio"; Keep(part, ""); return ""; }
            var l = FindLook(part, idOrMesh);
            if (l == null && renderers.ContainsKey(idOrMesh) && !Used(idOrMesh))      // malha ligada por AddMesh e ainda sem registro: vale nesta sessao, com os ajustes do padrao da parte
            {
                l = new AppearanceItem { id = idOrMesh, displayName = idOrMesh, part = part, meshName = idOrMesh, compressionShapes = Default(p)?.compressionShapes }; Clean(l); looks[l.id] = l; headMeshes.Add(l.meshName);
            }
            if (l == null) return $"{part}: aparencia desconhecida: {idOrMesh}";
            if (!renderers.ContainsKey(l.meshName)) return $"{l.id}: a malha {l.meshName} nao existe no modelo";
            var no = worn.Select(w => items[w]).FirstOrDefault(i => !WardrobeRules.Accepts(l, i)); if (no != null) return l.id + " nao combina com " + no.id;
            Keep(part, l.id == p.defaultItem ? null : l.id); return "";
        }
        void Keep(string part, string id) { appearance.RemoveAll(c => c.part == part); if (id != null) appearance.Add(new Choice { part = part, id = id }); }
        bool Used(string mesh) => fixedMeshes.Contains(mesh) || looks.Values.Any(l => l.meshName == mesh) || items.Values.Any(i => i.meshName == mesh || i.variants.Any(v => v.mesh == mesh));

        // ---------------------------------------------------------------- registrar em jogo (a malha ja deve estar no modelo; veja AddMesh)
        /// Acrescenta uma peca ao catalogo desta copia do personagem. regions: nomes das faixas do canal UVRegion, se outras pecas escondem partes dela.
        public Result RegisterItem(Item it, string[] regions = null)
        {
            if (!Load()) return Result.No("catalogo nao carregado");
            if (it == null || string.IsNullOrEmpty(it.id)) return Result.No("peca sem id"); Clean(it);
            var meshes = it.variants.Select(v => v.mesh).Append(it.meshName).ToArray(); var slot = slots.FirstOrDefault(s => s.id == it.slot);
            var E = new List<string>();
            if (items.ContainsKey(it.id)) E.Add("id repetido: " + it.id); if (slot == null) E.Add("slot desconhecido: " + it.slot);
            foreach (var m in meshes) if (m == null || !renderers.ContainsKey(m)) E.Add("malha ausente: " + m); else if (Used(m)) E.Add("malha ja usada: " + m);
            foreach (var w in it.variants.Select(v => v.when).Concat(it.hides.Select(h => h.when)).Concat(it.hideRules.Select(h => h.when)).Concat(it.compressesHairWhen).Concat(it.fitSurfaceStates.Select(s => s.when)))
                if (!string.IsNullOrEmpty(w) && w != "always" && !it.states.Any(s => s.values.Any(v => s.id + "." + v.id == w))) E.Add("estado desconhecido: " + w);
            if (E.Count == 0 && it.layer == 0) it.layer = slot.layer;
            if (E.Count == 0) E = WardrobeRules.CatalogProblems(items.Values.Append(it).ToList(), points);
            if (E.Count > 0) return Result.No(string.Join("; ", E));
            if (regions != null) regionNames[it.meshName] = regions;
            void Cover(Item over, Item under) { foreach (var h in over.hideRules) if (WardrobeRules.Matches(h.target, under)) over.hides = over.hides.Append(new Hide { when = h.when, mesh = under.meshName, regions = h.regions }).ToArray(); }
            foreach (var x in items.Values)
            {
                Cover(it, x); Cover(x, it);
                if (WardrobeRules.Clash(it, x)) { it.incompatibleItems = it.incompatibleItems.Union(new[] { x.id }).ToArray(); x.incompatibleItems = x.incompatibleItems.Union(new[] { it.id }).ToArray(); }
            }
            items[it.id] = it; if (it.onHead) headMeshes.UnionWith(meshes); headMeshes.UnionWith(it.variants.Where(v => v.when == "hood.up").Select(v => v.mesh));
            return Commit(Worn());
        }

        /// Tira do catalogo. Vestida, ela sai antes (com o que depende dela). Recusa se outra peca do catalogo cita esta e ficaria com uma referencia perdida.
        public Result UnregisterItem(string id)
        {
            if (!Load() || id == null || !items.TryGetValue(id, out var it)) return Result.No("peca desconhecida: " + id);
            var E = WardrobeRules.CatalogProblems(items.Values.Where(i => i != it).ToList(), points); if (E.Count > 0) return Result.No(string.Join("; ", E));
            string why = WardrobeRules.Unequip(items, Worn(), id, points, out var next); if (why != "") return Result.No(why);
            items.Remove(id); states.RemoveAll(s => s.item == id); regionNames.Remove(it.meshName);
            foreach (var x in items.Values) { x.incompatibleItems = x.incompatibleItems.Where(i => i != id).ToArray(); x.hides = x.hides.Where(h => h.mesh != it.meshName).ToArray(); }
            return Commit(next);
        }

        public Result RegisterAppearance(AppearanceItem l)
        {
            if (!Load()) return Result.No("catalogo nao carregado");
            if (l == null || string.IsNullOrEmpty(l.id)) return Result.No("aparencia sem id"); Clean(l);
            if (looks.ContainsKey(l.id)) return Result.No("id repetido: " + l.id);
            if (!parts.Any(p => p.id == l.part)) return Result.No("parte desconhecida: " + l.part);
            if (l.meshName == null || !renderers.ContainsKey(l.meshName)) return Result.No("malha ausente: " + l.meshName);
            if (Used(l.meshName)) return Result.No("malha ja usada: " + l.meshName);
            looks[l.id] = l; headMeshes.Add(l.meshName); return Commit(Worn());
        }
        /// Em uso, a parte volta ao padrao. O padrao nao pode ser tirado.
        public Result UnregisterAppearance(string id)
        {
            if (!Load() || id == null || !looks.ContainsKey(id)) return Result.No("aparencia desconhecida: " + id);
            if (parts.Any(p => p.defaultItem == id)) return Result.No(id + " e o padrao da parte");
            looks.Remove(id); appearance.RemoveAll(c => c.id == id); return Commit(Worn());
        }

        /// Liga ao esqueleto uma malha vinda de outro FBX (roupa, cabelo, barba) com os mesmos nomes de osso.
        /// Devolve a copia, ja filha do personagem. Depois use RegisterItem (roupa) ou RegisterAppearance (cabelo, barba), se ela ainda nao estiver no catalogo.
        public SkinnedMeshRenderer AddMesh(SkinnedMeshRenderer source)
        {
            if (!Load() || source == null) return null;
            var bones = new Dictionary<string, Transform>();
            foreach (var t in GetComponentsInChildren<Transform>(true)) bones[t.name] = t;
            var missing = source.bones.Where(b => b == null || !bones.ContainsKey(b.name)).ToArray();
            if (missing.Length > 0) { Debug.LogError(name + ": " + source.name + " usa ossos que nao existem no esqueleto", this); return null; }
            if (renderers.ContainsKey(source.name)) { Debug.LogError(name + ": ja existe uma malha chamada " + source.name, this); return null; }
            var body = renderers[bodyMesh];
            var go = new GameObject(source.name); go.layer = gameObject.layer; go.transform.SetParent(body.transform.parent, false);
            go.transform.localPosition = body.transform.localPosition; go.transform.localRotation = body.transform.localRotation; go.transform.localScale = body.transform.localScale;
            var r = go.AddComponent<SkinnedMeshRenderer>();
            r.sharedMesh = source.sharedMesh; r.sharedMaterials = source.sharedMaterials; r.quality = SkinQuality.Bone4;
            r.bones = source.bones.Select(b => bones[b.name]).ToArray(); r.rootBone = source.rootBone != null && bones.TryGetValue(source.rootBone.name, out var rb) ? rb : body.rootBone;
            r.localBounds = body.localBounds; renderers[r.name] = r; Refresh();
            return r;
        }

        // ---------------------------------------------------------------- salvar
        public SaveData Save()
        {
            if (!Load()) return null;
            string Mesh(string part) => Appearance(part)?.meshName ?? ""; bool Any(string state, string value) => equipped.Any(e => GetState(e, state) == value) || !equipped.Any(e => GetState(e, state) != null) && states.Any(s => s.state == state && s.value == value);
            // o que esta vestido vai completo, mesmo no padrao: se o padrao mudar um dia, o que foi salvo continua igual
            var worn = equipped.SelectMany(e => StatesOf(e).Select(s => new ItemState { item = e, state = s.id, value = GetState(e, s.id) })); var rest = states.Where(s => !equipped.Contains(s.item)).Select(s => new ItemState { item = s.item, state = s.state, value = s.value });
            return new SaveData { version = SchemaVersion, items = equipped.ToArray(), states = worn.Concat(rest).ToArray(), appearance = parts.Select(p => new Choice { part = p.id, id = Appearance(p.id)?.id ?? "" }).ToArray(),
                zipped = !Any("zipper", "open"), hoodUp = Any("hood", "up"), hair = Mesh("Hair"), beard = Mesh("Beard"), eyebrows = Mesh("Eyebrows"), eyes = Mesh("Eyes") };
        }

        /// Volta ao que foi salvo, em uma troca so. O que nao existe mais ou nao vale e ajustado e contado em notes, nunca em silencio:
        /// peca desconhecida ou sem apoio sai, estado desconhecido fica no padrao, aparencia desconhecida vira o padrao da parte.
        public Result Restore(SaveData d)
        {
            if (d == null) return Result.No("nada para restaurar"); if (!Load()) return Result.No("catalogo nao carregado");
            var notes = new List<string>(); var want = Some(d.items); if (d.version > SchemaVersion) notes.Add($"salvo por uma versao mais nova ({d.version})");
            var next = WardrobeRules.Repair(items, want, points); notes.AddRange(want.Distinct().Where(i => !next.Contains(i)).Select(i => (i != null && items.ContainsKey(i) ? "peca que nao pode ser usada assim: " : "peca desconhecida: ") + i));
            states.Clear();
            if (d.version < 3)      // ziper e capuz eram um valor so para o personagem
            { PutShared("zipper", d.zipped ? "closed" : "open", next); PutShared("hood", d.hoodUp ? "up" : "down", next); }
            else foreach (var s in Some(d.states)) if (Known(s) != null) Put(s.item, s.state, s.value); else notes.Add($"estado desconhecido: {s.item} {s.state}.{s.value}");
            var look = d.version >= 3 ? Some(d.appearance) : string.IsNullOrEmpty(d.eyes) ? new Choice[0]        // os mais antigos nao tem as partes: ficam as atuais
                : new[] { new Choice { part = "Hair", id = d.hair }, new Choice { part = "Beard", id = d.beard }, new Choice { part = "Eyebrows", id = d.eyebrows }, new Choice { part = "Eyes", id = d.eyes } }.Where(c => !string.IsNullOrEmpty(c.id) || parts.Any(p => p.id == c.part)).ToArray();        // vazio em uma parte que o personagem nao tem (barba) nao e erro
            foreach (var c in look) { string why = Choose(c.part, c.id, next); if (why != "") { notes.Add(why); Keep(c.part, null); } }
            foreach (var l in ChosenLooks()) foreach (var i in next.Where(i => !WardrobeRules.Accepts(l, items[i])).ToList()) { notes.Add(i + " nao combina com " + l.id); next = WardrobeRules.Repair(items, next.Where(x => x != i), points); }
            if (notes.Count > 0) Debug.LogWarning($"{name}: estado salvo ajustado: {string.Join("; ", notes)}", this);
            var r = Commit(next); r.notes = notes.ToArray(); return r;
        }

        // ---------------------------------------------------------------- aplicar
        /// Unico lugar que muda a roupa: a lista ja chega valida, tudo aparece de uma vez e so depois Changed e avisado.
        Result Commit(List<string> next, bool chosen = true)
        {
            if (keepUnderwear)      // opcional: nunca fica sem roupa de baixo
                foreach (var s in slots.Where(s => s.keepable && !next.Any(e => items[e].slot == s.id)))
                {
                    var first = items.Values.FirstOrDefault(i => i.slot == s.id && WardrobeRules.Problems(items, next.Append(i.id).ToList(), points, ChosenLooks()).Count == 0); if (first != null) next = next.Prepend(first.id).ToList();
                }
            var r = new Result { added = next.Except(equipped).ToArray(), removed = equipped.Except(next).ToArray() };
            equipped = next; Show(); ShowExtras(); if (chosen && !quiet) Mark(); Tell(); return r;
        }

        // no editor, uma troca feita por script so e salva com a cena se a Unity for avisada. Abrir a cena (Awake, Refresh) nao conta como troca
        void Mark()
        {
#if UNITY_EDITOR
            if (Application.isPlaying) return;
            UnityEditor.EditorUtility.SetDirty(this);
            if (UnityEditor.PrefabUtility.IsPartOfPrefabInstance(this)) UnityEditor.PrefabUtility.RecordPrefabInstancePropertyModifications(this);
            if (gameObject.scene.IsValid()) UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(gameObject.scene);
#endif
        }

        // quem escuta pode trocar de roupa de novo: a troca acontece na hora, mas o aviso dela espera este terminar, sem recursao
        void Tell()
        {
            if (telling) { again = true; return; }
            telling = true;
            try
            {
                int n = 0; do { again = false; Changed?.Invoke(); } while (again && ++n < 8);
                if (again) Debug.LogWarning(name + ": quem escuta Changed troca a roupa toda vez que e avisado; parei de avisar", this);
            }
            finally { telling = again = false; }
        }

        /// Confere a lista e mostra tudo de novo.
        public void Refresh() { if (Load()) Commit(Worn(), false); }

        bool Active(Item i, string when)
        {
            if (string.IsNullOrEmpty(when) || when == "always") return true;
            int c = when.IndexOf('.'); return c > 0 && GetState(i.id, when.Substring(0, c)) == when.Substring(c + 1);
        }

        void Show()
        {
            var worn = equipped.Select(e => items[e]).ToList(); var visible = new HashSet<string>(fixedMeshes);
            var hide = new Dictionary<string, HashSet<string>>();
            foreach (var it in worn)
            {
                if (it.visibleWith.Length > 0 && !it.visibleWith.Any(t => worn.Any(o => o != it && WardrobeRules.Matches(t, o)))) continue;
                visible.Add(it.meshName);
                foreach (var v in it.variants) if (Active(it, v.when)) visible.Add(v.mesh);
                foreach (var h in it.hides)
                {
                    if (!Active(it, h.when)) continue;
                    if (!hide.TryGetValue(h.mesh, out var set)) hide[h.mesh] = set = new HashSet<string>();
                    set.UnionWith(h.regions);
                }
            }
            bool flat = worn.Any(i => i.compressesHairWhen.Any(w => Active(i, w)));
            foreach (var l in ChosenLooks())
            {
                if (!l.hiddenBy.Any(h => worn.Any(i => WardrobeRules.Matches(h.target, i) && Active(i, h.when)))) visible.Add(l.meshName);
                foreach (var s in l.compressionShapes) Shape(l.meshName, s, flat ? 100 : 0);
            }
            visible.RemoveWhere(m => hide.TryGetValue(m, out var s) && s.Contains("*"));

            foreach (var kv in renderers)
            {
                if (kv.Value == null) continue;       // objeto apagado na cena
                bool on = visible.Contains(kv.Key);
                kv.Value.gameObject.SetActive(on);
                if (on && regionNames.TryGetValue(kv.Key, out var names)) CutRegions(kv.Value, names, hide.TryGetValue(kv.Key, out var h) ? h : null);
            }

            // bolsas: uma forma de ajuste conforme a peca de cima mais externa
            var top = worn.Where(i => !string.IsNullOrEmpty(i.fitSurface)).OrderByDescending(i => i.layer).FirstOrDefault();
            string fit = "Bare";
            if (top != null) { var s = top.fitSurfaceStates.FirstOrDefault(x => Active(top, x.when)); fit = s != null ? s.surface : top.fitSurface; }
            foreach (var it in worn)
            {
                foreach (var s in it.states)
                {
                    string now = GetState(it.id, s.id);
                    foreach (var shape in s.values.SelectMany(v => v.shapes).Select(x => x.shape).Distinct())
                    {
                        float w = 100 * (s.values.First(v => v.id == now).shapes.FirstOrDefault(x => x.shape == shape)?.weight ?? 0);
                        Shape(it.meshName, shape, w); foreach (var v in it.variants) Shape(v.mesh, shape, w);
                    }
                }
                if (it.fitShapes.Length == 0) continue;
                string use = it.fitShapes.Contains(fit) ? fit : it.fitFallbacks.FirstOrDefault(f => f.surface == fit)?.shape;
                foreach (var s in it.fitShapes) Shape(it.meshName, s, s == use ? 100 : 0);
            }
        }

        int ShapeIndex(string mesh, string shape)
        {
            if (string.IsNullOrEmpty(shape) || string.IsNullOrEmpty(mesh) || !renderers.TryGetValue(mesh, out var r) || r == null || r.sharedMesh == null) return -1;
            for (int i = 0; i < r.sharedMesh.blendShapeCount; i++)
            {
                string n = r.sharedMesh.GetBlendShapeName(i);
                if (n == shape || n.EndsWith("." + shape)) return i;
            }
            return -1;
        }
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
}
