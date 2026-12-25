using System.Linq;
using UnityEngine;
using UnityEngine.Serialization;

/// O Thomas: tudo de ModularOutfit, mais os atalhos que ja existiam antes de cada peca ter o proprio estado.
/// Uso: outfit.ApplyPreset("Summer"); outfit.Equip("Jacket_Olive"); outfit.Unequip("Back"); outfit.SetState("Jacket_Olive", "hood", "up"); outfit.SetAppearance("Beard", "");
[ExecuteAlways]
public class ThomasOutfit : ModularOutfit
{
    // Campos da versao anterior. So sao lidos para converter cenas e prefabs salvos com ela; depois voltam ao valor neutro.
    const string None = "?";
    [SerializeField, HideInInspector, FormerlySerializedAs("jacketZipped")] bool oldZipped = true;
    [SerializeField, HideInInspector, FormerlySerializedAs("jacketHoodUp")] bool oldHoodUp = false;
    [SerializeField, HideInInspector, FormerlySerializedAs("hair")] string oldHair = None;
    [SerializeField, HideInInspector, FormerlySerializedAs("beard")] string oldBeard = None;
    [SerializeField, HideInInspector, FormerlySerializedAs("eyebrows")] string oldEyebrows = None;
    [SerializeField, HideInInspector, FormerlySerializedAs("eyes")] string oldEyes = None;

    protected override void ReadOldFields()
    {
        if (!oldZipped) PutShared("zipper", "open", Equipped); if (oldHoodUp) PutShared("hood", "up", Equipped); oldZipped = true; oldHoodUp = false;
        foreach (var (part, mesh) in new[] { ("Hair", oldHair), ("Beard", oldBeard), ("Eyebrows", oldEyebrows), ("Eyes", oldEyes) })
            if (mesh != None) { string why = Choose(part, mesh, new System.Collections.Generic.List<string>()); if (why != "") Debug.LogWarning(name + ": " + why, this); }
        oldHair = oldBeard = oldEyebrows = oldEyes = None;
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
    public string beard { get => Appearance("Beard")?.meshName ?? ""; set => SetAppearance("Beard", value); }
    public string eyebrows { get => Appearance("Eyebrows")?.meshName ?? ""; set => SetAppearance("Eyebrows", value); }
    public string eyes { get => Appearance("Eyes")?.meshName ?? ""; set => SetAppearance("Eyes", value); }
}
