using System;
using UnityEngine;

namespace NothingOutside.Characters
{
    /// O que precisa ser salvo de um personagem. Vira texto com ToJson() e volta com FromJson(). Criado por CharacterOutfit.SaveState().
    /// A parte de roupa e aparencia (version, items, states, appearance e os campos antigos) e a de CharacterOutfit.SaveData.
    [Serializable]
    public class CharacterState : CharacterOutfit.SaveData
    {
        [Serializable] public class Equipment { public string point, id; }
        [Serializable] public class Condition { public string id; public float value; }

        public string character, preset;                  // preset: conjunto vestido por inteiro na hora de salvar; so informa, quem manda e items
        public CharacterOutfit.Choice[] materials;    // variante de material por parte (cor do cabelo); sem a parte = o material padrao
        public Equipment[] equipment;                     // id do objeto em cada encaixe Attach_*
        public Condition[] conditions;                    // reservado: ferimento, sujeira, umidade, peso... so guarda, nao muda a aparencia
        // formatos anteriores: so lidos
        [SerializeField] string hairStyle, hairMaterial;  // CharacterState, versao 1
        [SerializeField] string[] worn;                   // formato mais antigo

        public CharacterState() { zipped = true; }           // o formato antigo sem o campo queria dizer fechado

        public string ToJson() => JsonUtility.ToJson(this);
        public static CharacterState FromJson(string json)
        {
            if (string.IsNullOrEmpty(json)) return null;
            var s = JsonUtility.FromJson<CharacterState>(json); s?.Upgrade(); return s;
        }

        /// Passa os nomes de campos antigos para os atuais. Ziper, capuz e nomes de malha quem converte e Restore, pela versao.
        public void Upgrade()
        {
            if ((items == null || items.Length == 0) && worn != null && worn.Length > 0) items = worn;
            if (version < 3 && !string.IsNullOrEmpty(hairStyle)) hair = hairStyle;
            if ((materials == null || materials.Length == 0) && !string.IsNullOrEmpty(hairMaterial)) materials = new[] { new CharacterOutfit.Choice { part = "Hair", id = hairMaterial } };
            worn = null; hairStyle = hairMaterial = ""; items ??= Array.Empty<string>(); materials ??= Array.Empty<CharacterOutfit.Choice>(); equipment ??= Array.Empty<Equipment>(); conditions ??= Array.Empty<Condition>();
        }
    }
}
