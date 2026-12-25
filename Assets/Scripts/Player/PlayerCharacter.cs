using System.Collections.Generic;
using NothingOutside.Characters;
using UnityEngine;
using UnityEngine.Serialization;

namespace NothingOutside.Player
{
    /// Who the player controls. Every character is independent and keeps their own clothes, position and state.
    /// The choice and the clothes are in the Inspector of this component (Editor/PlayerCharacterEditor.cs).
    [DefaultExecutionOrder(-90)]
    [DisallowMultipleComponent]
    [RequireComponent(typeof(PlayerController))]
    public class PlayerCharacter : MonoBehaviour
    {
        [SerializeField] List<Character> characters = new List<Character>();
        [SerializeField, FormerlySerializedAs("character")] int chosen;
        [Tooltip("On: only the controlled character is in the scene, and switching puts the other one in the same place.\nOff: everybody stays where they are and keeps living")]
        [SerializeField] bool hideOthers = true;

        public IReadOnlyList<Character> Characters => characters;
        public int Chosen => chosen;
        public Character Current => chosen >= 0 && chosen < characters.Count ? characters[chosen] : null;
        public bool HideOthers { get => hideOthers; set { hideOthers = value; ShowOnlyWhoShould(); } }

        void Awake() => Choose(chosen);

        public void Choose(Character character) => Choose(characters.IndexOf(character));

        public void Choose(int index)
        {
            if (index < 0 || index >= characters.Count || characters[index] == null)
            {
                Debug.LogError("PlayerCharacter: there is no character " + index, this);
                return;
            }

            var previous = Current;
            chosen = index;
            ShowOnlyWhoShould();
            if (!Application.isPlaying) return;

            if (hideOthers && previous != null && previous != Current)
                Current.Mover.Teleport(previous.transform.position, previous.transform.rotation);
            GetComponent<PlayerController>().Take(Current);
        }

        public void Add(Character character)
        {
            if (character == null || characters.Contains(character)) return;
            characters.Add(character);
            ShowOnlyWhoShould();
        }

        void ShowOnlyWhoShould()
        {
            // the controlled one first: the camera is inside whoever is being hidden
            foreach (var c in characters)
                if (c != null && c == Current) c.gameObject.SetActive(true);
            foreach (var c in characters)
                if (c != null && c != Current) c.gameObject.SetActive(!hideOthers);
        }
    }
}
