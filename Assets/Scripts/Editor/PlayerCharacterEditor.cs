using System;
using System.Linq;
using NothingOutside.Characters;
using NothingOutside.Player;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace NothingOutside.EditorTools
{
    /// The Inspector of the Player: choose who to play, then tick the clothes to wear.
    /// Works while editing (saved with the scene) and in Play (lost when it stops, as anything else).
    [CustomEditor(typeof(PlayerCharacter))]
    public class PlayerCharacterEditor : Editor
    {
        string refused = "";
        bool showValues;
        CharacterConfig toAdd;

        void OnEnable() => Undo.undoRedoPerformed += AfterUndo;
        void OnDisable() => Undo.undoRedoPerformed -= AfterUndo;

        // Undo brings back the list of clothes; the meshes have to follow it
        void AfterUndo()
        {
            var player = target as PlayerCharacter;
            if (player == null) return;
            foreach (var c in player.Characters)
                if (c != null && c.Outfit != null) c.Outfit.Refresh();
            Repaint();
        }

        public override void OnInspectorGUI()
        {
            var player = (PlayerCharacter)target;

            EditorGUILayout.LabelField("Jogar com", EditorStyles.boldLabel);
            var names = player.Characters.Select(c => c == null ? "(vazio)" : c.config != null ? c.config.fullName : c.name).ToArray();
            int next = GUILayout.Toolbar(player.Chosen, names, GUILayout.Height(28));
            if (next != player.Chosen)
            {
                Choose(player, next);
                refused = "";
            }
            DrawHideOthers(player);

            var person = player.Current;
            if (person == null || person.Outfit == null)
            {
                EditorGUILayout.HelpBox("Escolha ou adicione um personagem.", MessageType.Warning);
            }
            else
            {
                DrawClothes(person.Outfit);
                DrawValues(person.config);
            }
            DrawAdd(player);

            if (refused != "")
                EditorGUILayout.HelpBox(refused, MessageType.Info);
            if (Application.isPlaying)
                EditorGUILayout.HelpBox("No Play, o que você mudar aqui volta ao que era quando parar (menos os valores de movimento, que ficam no arquivo do personagem).", MessageType.None);
        }

        void DrawHideOthers(PlayerCharacter player)
        {
            bool hide = EditorGUILayout.ToggleLeft(new GUIContent("Esconder os outros", "Ligado: só quem você controla aparece. Desligado: todos ficam na cena, cada um no seu lugar"), player.HideOthers);
            if (hide != player.HideOthers) Record(player, "Esconder os outros", () => player.HideOthers = hide);
        }

        void DrawClothes(CharacterOutfit outfit)
        {
            EditorGUILayout.Space();
            var presets = outfit.Presets.ToList();
            int now = presets.FindIndex(outfit.IsWearing);
            var names = presets.Select(p => p.displayName).ToList();
            if (now < 0)
            {
                names.Add("Personalizado");
                now = names.Count - 1;
            }
            int next = EditorGUILayout.Popup("Conjunto pronto", now, names.ToArray());
            if (next != now && next < presets.Count)
                Change(outfit, () => outfit.ApplyPreset(presets[next].id));

            foreach (var slot in outfit.Slots)
            {
                var garments = outfit.Items.Where(i => i.slot == slot.id).ToList();
                if (garments.Count == 0) continue;
                EditorGUILayout.Space(4);
                EditorGUILayout.LabelField(slot.displayName, EditorStyles.boldLabel);
                foreach (var garment in garments)
                    DrawGarment(outfit, garment);
            }
        }

        void DrawGarment(CharacterOutfit outfit, CharacterOutfit.Item garment)
        {
            bool worn = outfit.IsEquipped(garment.id);
            bool wear = EditorGUILayout.ToggleLeft(garment.displayName, worn);
            if (wear != worn)
                Change(outfit, () => wear ? outfit.Equip(garment.id) : outfit.Unequip(garment.id));
            if (!worn) return;

            EditorGUI.indentLevel += 2;
            foreach (var state in garment.states)
            {
                int now = Array.FindIndex(state.values, v => v.id == outfit.GetState(garment.id, state.id));
                int next = EditorGUILayout.Popup(state.displayName, now, state.values.Select(v => v.displayName).ToArray());
                if (next != now)
                    Change(outfit, () => outfit.SetState(garment.id, state.id, state.values[next].id));
            }
            EditorGUI.indentLevel -= 2;
        }

        // the numbers live in the asset of the character; this only shows it here
        void DrawValues(CharacterConfig config)
        {
            if (config == null) return;
            EditorGUILayout.Space();
            showValues = EditorGUILayout.Foldout(showValues, "Movimento, altura e câmera de " + config.displayName, true);
            if (!showValues) return;
            var values = new SerializedObject(config);
            var p = values.GetIterator();
            for (bool first = true; p.NextVisible(first); first = false)
                if (p.name != "m_Script") EditorGUILayout.PropertyField(p, true);
            values.ApplyModifiedProperties();
        }

        void DrawAdd(PlayerCharacter player)
        {
            if (Application.isPlaying) return;
            EditorGUILayout.Space();
            using (new EditorGUILayout.HorizontalScope())
            {
                toAdd = (CharacterConfig)EditorGUILayout.ObjectField("Adicionar personagem", toAdd, typeof(CharacterConfig), false);
                using (new EditorGUI.DisabledScope(toAdd == null || toAdd.prefab == null))
                    if (GUILayout.Button("Adicionar", GUILayout.Width(80)))
                    {
                        Add(player, toAdd);
                        toAdd = null;
                    }
            }
        }

        void Change(CharacterOutfit outfit, Func<CharacterOutfit.Result> change)
        {
            if (!Application.isPlaying)
                Undo.RecordObject(outfit, "Roupa");
            refused = change().reason;
            GUIUtility.ExitGUI();        // the lists above are out of date now
        }

        public static void Choose(PlayerCharacter player, int who) => Record(player, "Trocar personagem", () => player.Choose(who));

        public static Character Add(PlayerCharacter player, CharacterConfig config)
        {
            var body = (GameObject)PrefabUtility.InstantiatePrefab(config.prefab, player.gameObject.scene);
            var person = Character.Create(config, player.transform, body);
            Undo.RegisterCreatedObjectUndo(person.gameObject, "Adicionar personagem");
            Record(player, "Adicionar personagem", () => player.Add(person));
            return person;
        }

        static void Record(PlayerCharacter player, string what, Action change)
        {
            if (Application.isPlaying)
            {
                change();
                return;
            }
            var touched = player.Characters.Where(c => c != null).Select(c => (UnityEngine.Object)c.gameObject).Append(player).ToArray();
            Undo.RecordObjects(touched, what);
            change();
            foreach (var o in touched)
            {
                EditorUtility.SetDirty(o);
                if (PrefabUtility.IsPartOfPrefabInstance(o)) PrefabUtility.RecordPrefabInstancePropertyModifications(o);
            }
            EditorSceneManager.MarkSceneDirty(player.gameObject.scene);
        }
    }
}
