using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

/// The Inspector of the Player: choose Thomas or Kate, then tick the clothes to wear.
/// Works while editing (saved with the scene) and in Play (lost when it stops, as anything else).
[CustomEditor(typeof(PlayerCharacter))]
public class PlayerCharacterEditor : Editor
{
    // Thomas and Kate have separate clothing scripts; this is what the screen needs from either
    class Wardrobe
    {
        public Component outfit;
        public List<(string id, string name, bool worn)> presets;
        public List<(string name, List<Garment> garments)> slots;
        public Func<string, string> applyPreset, wear, remove;           // return why it was refused, or ""
        public Func<string, string, string, string> setState;
        public Action refresh;
    }

    class Garment { public string id, name; public bool worn; public List<GarmentState> states; }
    class GarmentState { public string id, name, now; public string[] values, names; }

    static readonly string[] Names = { "Thomas William Carter", "Kate Victoria Crawford" };
    string refused = "";

    void OnEnable() => Undo.undoRedoPerformed += AfterUndo;
    void OnDisable() => Undo.undoRedoPerformed -= AfterUndo;

    // Undo brings back the list of clothes; the meshes have to follow it
    void AfterUndo()
    {
        var player = target as PlayerCharacter;
        if (player == null) return;
        Open(player)?.refresh();
        Repaint();
    }

    public override void OnInspectorGUI()
    {
        var player = (PlayerCharacter)target;

        EditorGUILayout.LabelField("Jogar com", EditorStyles.boldLabel);
        int now = (int)player.Character;
        int chosen = GUILayout.Toolbar(now, Names, GUILayout.Height(28));
        if (chosen != now)
        {
            Choose(player, (PlayerCharacter.Who)chosen);
            refused = "";
        }

        var wardrobe = Open(player);
        if (wardrobe == null)
        {
            EditorGUILayout.HelpBox("Ligue o Thomas e a Kate nos campos abaixo.", MessageType.Warning);
            DrawBodies();
            return;
        }

        EditorGUILayout.Space();
        DrawPreset(wardrobe);

        foreach (var slot in wardrobe.slots)
        {
            EditorGUILayout.Space(4);
            EditorGUILayout.LabelField(slot.name, EditorStyles.boldLabel);
            foreach (var garment in slot.garments)
                DrawGarment(wardrobe, garment);
        }

        if (player.Character == PlayerCharacter.Who.Kate)
            DrawKateValues();

        if (refused != "")
            EditorGUILayout.HelpBox(refused, MessageType.Info);
        if (Application.isPlaying)
            EditorGUILayout.HelpBox("No Play, o que você mudar aqui volta ao que era quando parar.", MessageType.None);
    }

    void DrawBodies()
    {
        serializedObject.Update();
        EditorGUILayout.PropertyField(serializedObject.FindProperty("thomas"));
        EditorGUILayout.PropertyField(serializedObject.FindProperty("kate"));
        serializedObject.ApplyModifiedProperties();
    }

    // Read when Play starts
    void DrawKateValues()
    {
        serializedObject.Update();
        EditorGUILayout.Space();
        EditorGUILayout.LabelField("Movimento da Kate", EditorStyles.boldLabel);
        using (new EditorGUI.DisabledScope(Application.isPlaying))
        {
            EditorGUILayout.PropertyField(serializedObject.FindProperty("kateWalkSpeed"), new GUIContent("Andar (m/s)"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("kateRunSpeed"), new GUIContent("Correr (m/s)"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("kateCrouchSpeed"), new GUIContent("Agachada (m/s)"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("kateEyesLower"), new GUIContent("Câmera mais baixa (m)"));
        }
        serializedObject.ApplyModifiedProperties();
    }

    void DrawPreset(Wardrobe w)
    {
        int now = w.presets.FindIndex(p => p.worn);
        var names = w.presets.Select(p => p.name).ToList();
        if (now < 0)
        {
            names.Add("Personalizado");
            now = names.Count - 1;
        }

        int next = EditorGUILayout.Popup("Conjunto pronto", now, names.ToArray());
        if (next != now && next < w.presets.Count)
            Change(w, () => w.applyPreset(w.presets[next].id));
    }

    void DrawGarment(Wardrobe w, Garment g)
    {
        bool worn = EditorGUILayout.ToggleLeft(g.name, g.worn);
        if (worn != g.worn)
            Change(w, () => worn ? w.wear(g.id) : w.remove(g.id));

        if (!g.worn)
            return;

        EditorGUI.indentLevel += 2;
        foreach (var s in g.states)
        {
            int now = Array.IndexOf(s.values, s.now);
            int next = EditorGUILayout.Popup(s.name, now, s.names);
            if (next != now)
                Change(w, () => w.setState(g.id, s.id, s.values[next]));
        }
        EditorGUI.indentLevel -= 2;
    }

    void Change(Wardrobe w, Func<string> change)
    {
        if (!Application.isPlaying)
            Undo.RecordObject(w.outfit, "Roupa");
        refused = change();
        GUIUtility.ExitGUI();        // the lists above are out of date now
    }

    public static void Choose(PlayerCharacter player, PlayerCharacter.Who who)
    {
        if (Application.isPlaying)
        {
            player.Choose(who);
            return;
        }

        var controller = player.GetComponent<PlayerController>();
        var touched = new UnityEngine.Object[] { player, controller, player.thomas ? player.thomas.gameObject : null, player.kate ? player.kate.gameObject : null }.Where(o => o != null).ToArray();
        Undo.RecordObjects(touched, "Jogar com " + who);
        player.Choose(who);
        foreach (var o in touched)
        {
            EditorUtility.SetDirty(o);
            if (PrefabUtility.IsPartOfPrefabInstance(o))
                PrefabUtility.RecordPrefabInstancePropertyModifications(o);
        }
        EditorSceneManager.MarkSceneDirty(player.gameObject.scene);
    }

    // ========================================
    // THE TWO WARDROBES
    // ========================================

    static Wardrobe Open(PlayerCharacter player)
    {
        if (player.Character == PlayerCharacter.Who.Thomas)
            return player.thomas != null ? Open(player.thomas) : null;
        return player.kate != null ? Open(player.kate) : null;
    }

    static Wardrobe Open(ThomasOutfit o) => new Wardrobe
    {
        outfit = o,
        presets = o.Presets.Select(p => (p.id, p.displayName, o.IsWearing(p))).ToList(),
        slots = o.Slots.Select(s => (s.displayName, o.Items.Where(i => i.slot == s.id).Select(i => new Garment
        {
            id = i.id, name = i.displayName, worn = o.IsEquipped(i.id),
            states = i.states.Select(t => new GarmentState { id = t.id, name = t.displayName, now = o.GetState(i.id, t.id), values = t.values.Select(v => v.id).ToArray(), names = t.values.Select(v => v.displayName).ToArray() }).ToList()
        }).ToList())).Where(s => s.Item2.Count > 0).ToList(),
        applyPreset = id => o.ApplyPreset(id).reason, wear = id => o.Equip(id).reason, remove = id => o.Unequip(id).reason,
        setState = (item, state, value) => o.SetState(item, state, value).reason,
        refresh = o.Refresh
    };

    static Wardrobe Open(KateOutfit o) => new Wardrobe
    {
        outfit = o,
        presets = o.Presets.Select(p => (p.id, p.displayName, o.IsWearing(p))).ToList(),
        slots = o.Slots.Select(s => (s.displayName, o.Items.Where(i => i.slot == s.id).Select(i => new Garment
        {
            id = i.id, name = i.displayName, worn = o.IsEquipped(i.id),
            states = i.states.Select(t => new GarmentState { id = t.id, name = t.displayName, now = o.GetState(i.id, t.id), values = t.values.Select(v => v.id).ToArray(), names = t.values.Select(v => v.displayName).ToArray() }).ToList()
        }).ToList())).Where(s => s.Item2.Count > 0).ToList(),
        applyPreset = id => o.ApplyPreset(id).reason, wear = id => o.Equip(id).reason, remove = id => o.Unequip(id).reason,
        setState = (item, state, value) => o.SetState(item, state, value).reason,
        refresh = o.Refresh
    };
}
