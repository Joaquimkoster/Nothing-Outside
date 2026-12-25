using System;
using System.Collections.Generic;
using System.Linq;
using Item = NothingOutside.Characters.CharacterOutfit.Item;
using Look = NothingOutside.Characters.CharacterOutfit.AppearanceItem;

namespace NothingOutside.Characters
{
    /// Regras do que pode ser usado junto. Funcoes puras: nao mudam nada, nao conhecem nenhuma peca nem personagem pelo nome.
    /// Tudo vem do catalogo (requires, incompatible, slots). As mesmas regras existem em Tools/CharacterPipeline/rules.py; o teste compara as duas.
    /// Alvo: "garment:Id", "slot:Id", "category:nome", "layer:3" ou "attachment:Attach_X".
    public static class WardrobeRules
    {
        const string Point = "attachment:";

        public static bool Matches(string target, Item i)
        {
            int c = target.IndexOf(':'); if (c < 0) return false;
            string name = target.Substring(c + 1);
            switch (target.Substring(0, c))
            {
                case "garment": return i.id == name;
                case "slot": return i.slot == name;
                case "category": return i.category == name;
                case "layer": return i.layer.ToString() == name;
                default: return false;
            }
        }

        /// Uma recusa a outra.
        public static bool Refuses(Item a, Item b) => a.incompatible.Any(t => Matches(t, b)) || b.incompatible.Any(t => Matches(t, a));
        /// Mesmo slot, ou uma recusa a outra.
        public static bool Clash(Item a, Item b) => a.id != b.id && (a.slot == b.slot || Refuses(a, b));
        public static bool Met(CharacterOutfit.Rule r, IEnumerable<Item> others, ICollection<string> points) =>
            r.anyOf.Any(t => t.StartsWith(Point) ? points.Contains(t.Substring(Point.Length)) : others.Any(o => Matches(t, o)));
        /// Cabelo ou barba com compatibleAccessories so opina sobre o que vai na cabeca.
        public static bool Accepts(Look l, Item i) => !i.onHead || l.compatibleAccessories.Length == 0 || l.compatibleAccessories.Any(t => Matches(t, i));

        /// Pecas com tudo de que precisam, a partir das que nao precisam de nada: duas que so se apoiam uma na outra nao contam.
        public static List<Item> Supported(IList<Item> worn, ICollection<string> points)
        {
            var good = new List<Item>(); bool more = true;
            while (more)
            {
                more = false;
                foreach (var i in worn) if (!good.Contains(i) && i.requires.All(r => Met(r, good, points))) { good.Add(i); more = true; }
            }
            return worn.Where(good.Contains).ToList();
        }

        static string Need(Item i, ICollection<Item> good, ICollection<string> points) =>
            string.Join(" e ", i.requires.Where(r => !Met(r, good, points)).Select(r => string.Join(" ou ", r.anyOf.Select(t => t.Substring(t.IndexOf(':') + 1)))));

        static string Finish(List<Item> want, List<Item> good, ICollection<string> points, List<string> before, out List<string> next)
        {
            next = before;
            foreach (var i in want)
                if (!good.Contains(i) && i.requires.Any(r => r.onLoss == "reject" && !Met(r, good, points))) return i.id + " precisa de " + Need(i, good, points) + " e nao pode ficar sem";
            next = good.Select(i => i.id).ToList(); return "";
        }

        /// Devolve o motivo da recusa ("" = pode) e como fica a roupa inteira depois.
        public static string Equip(IReadOnlyDictionary<string, Item> by, List<string> worn, string id, ICollection<string> points, IEnumerable<Look> looks, out List<string> next)
        {
            next = worn; if (id == null || !by.TryGetValue(id, out var it)) return "peca desconhecida: " + id;
            var now = worn.Where(w => w != id).Select(w => by[w]).ToList(); var hit = now.Where(x => Clash(it, x)).ToList();
            var no = hit.FirstOrDefault(x => Refuses(it, x) && (it.onConflict == "reject" || x.onConflict == "reject")); if (no != null) return id + " nao combina com " + no.id;
            var look = looks.FirstOrDefault(l => !Accepts(l, it)); if (look != null) return id + " nao combina com " + look.id;
            var want = now.Except(hit).Append(it).ToList(); var good = Supported(want, points);
            return good.Contains(it) ? Finish(want, good, points, worn, out next) : id + " precisa de " + Need(it, good, points);
        }

        /// Id da peca ou nome do slot. O que dependia dela sai junto, na mesma troca.
        public static string Unequip(IReadOnlyDictionary<string, Item> by, List<string> worn, string idOrSlot, ICollection<string> points, out List<string> next)
        {
            var want = worn.Select(w => by[w]).Where(i => i.id != idOrSlot && i.slot != idOrSlot).ToList(); return Finish(want, Supported(want, points), points, worn, out next);
        }

        /// Por que um conjunto completo nao vale; vazio = vale.
        public static List<string> Problems(IReadOnlyDictionary<string, Item> by, IList<string> ids, ICollection<string> points, IEnumerable<Look> looks)
        {
            var E = ids.Where(i => !by.ContainsKey(i)).Select(i => "peca desconhecida: " + i).ToList(); if (ids.Distinct().Count() != ids.Count) E.Add("peca repetida");
            var got = ids.Distinct().Where(by.ContainsKey).Select(i => by[i]).ToList();
            for (int a = 0; a < got.Count; a++) for (int b = a + 1; b < got.Count; b++) if (Clash(got[a], got[b])) E.Add(got[a].id + " nao combina com " + got[b].id);
            foreach (var l in looks) foreach (var i in got) if (!Accepts(l, i)) E.Add(i.id + " nao combina com " + l.id);
            var good = Supported(got, points); foreach (var i in got) if (!good.Contains(i)) E.Add(i.id + " precisa de " + Need(i, good, points));
            return E;
        }

        /// Roupa salva que pode ser antiga ou errada: a primeira peca de um conflito fica, o que perdeu o apoio sai. A ordem salva decide, sempre igual.
        public static List<string> Repair(IReadOnlyDictionary<string, Item> by, IEnumerable<string> ids, ICollection<string> points)
        {
            var got = new List<Item>();
            foreach (var id in ids) if (id != null && by.TryGetValue(id, out var i) && !got.Contains(i) && !got.Any(x => Clash(i, x))) got.Add(i);
            return Supported(got, points).Select(i => i.id).ToList();
        }

        /// Referencias que nao levam a nada e pecas que nunca poderiam ser vestidas (dependencia circular).
        public static List<string> CatalogProblems(IList<Item> items, ICollection<string> points)
        {
            var E = new List<string>();
            foreach (var i in items)
                foreach (var t in i.incompatible.Concat(i.visibleWith).Concat(i.requires.SelectMany(r => r.anyOf)))
                    if (t.StartsWith(Point) ? !points.Contains(t.Substring(Point.Length)) : !items.Any(x => x != i && Matches(t, x))) E.Add(i.id + ": " + t + " nao existe");
            if (E.Count > 0) return E;
            var good = new List<Item>(); bool more = true;
            while (more)
            {
                more = false;
                foreach (var i in items) if (!good.Contains(i) && i.requires.All(r => Met(r, good.Where(x => !Clash(i, x)), points))) { good.Add(i); more = true; }
            }
            foreach (var i in items) if (!good.Contains(i)) E.Add(i.id + (i.requires.Any(r => !Met(r, items.Where(x => x != i && !Clash(i, x)), points)) ? ": so e atendida por pecas que ela recusa" : ": dependencia circular"));
            return E;
        }
    }
}
