using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace NothingOutside.EditorTools
{
    /// Completa um Animator Controller sem nunca refaze-lo. So cuida do que esta na secao "controller" de Metadata/Animations.json;
    /// parametros, estados, transicoes, camadas, mascaras, blend trees, behaviours e ajustes feitos a mao ficam como estao.
    ///
    /// O que ja foi criado por aqui, e com que valor, fica anotado no .meta do Animator (userData). Assim da para saber:
    /// falta e nunca existiu: criar | falta mas ja existiu: alguem apagou, nao volta | tem outro valor: alguem ajustou, fica.
    /// Nao conhece nenhum personagem: recebe o caminho, o json e uma funcao que acha o clipe pelo id.
    public static class AnimatorMerge
    {
        [Serializable] class ClipFile { public Config controller; public ClipInfo[] animations; }
        [Serializable] class ClipInfo { public string id; public float naturalSpeed, direction; }
        [Serializable] public class Config { public string layer; public Param[] parameters; public Blend[] blendStates; public Single[] states; public Link[] transitions; }
        [Serializable] public class Param { public string name, type; public bool @default; }
        [Serializable] public class Set { public string prefix; public float speed; }
        [Serializable] public class Blend { public string name, idle, parameterX, parameterY; public bool @default; public float[] position; public Set[] sets; }
        [Serializable] public class Single { public string name, clip; public float speed = 1; public bool @default; public float[] position; }
        [Serializable] public class Link { public string from, to; public float duration, exitTime = -1; public string[] when; }
        [Serializable] class Memory { public List<string> keys = new List<string>(), values = new List<string>(); }

        class Book
        {
            public readonly Dictionary<string, string> old, now = new Dictionary<string, string>(); public readonly List<string> notes = new List<string>(); public bool dirty;
            public Book(Memory m) { old = m.keys.Zip(m.values, (k, v) => (k, v)).ToDictionary(x => x.k, x => x.v); }
            /// true: precisa criar
            public bool Missing(string key, bool exists)
            {
                if (!now.ContainsKey(key)) now[key] = old.TryGetValue(key, out var v) ? v : ""; if (exists) return false;
                if (!old.ContainsKey(key)) return dirty = true; notes.Add("apagado a mao, nao recriado: " + key); return false;
            }
            /// true: pode gravar o valor novo
            public bool Free(string key, string current, string wanted)
            {
                if (current == wanted) { now[key] = wanted; return false; }
                if (old.TryGetValue(key, out var last) && last == current) { now[key] = wanted; dirty = true; return true; }
                now[key] = last ?? wanted; notes.Add("ajuste manual mantido: " + key + " (" + current + ")"); return false;
            }
        }

        static string Text(float v) => v.ToString("0.####", CultureInfo.InvariantCulture);
        static string Text(ChildMotion c) => Text(c.position.x) + " " + Text(c.position.y) + " x" + Text(c.timeScale);
        static string Text(AnimatorStateTransition t) => Text(t.duration) + " " + (t.hasExitTime ? Text(t.exitTime) : "-") + string.Concat(t.conditions.Where(c => c.mode == AnimatorConditionMode.Greater).Select(c => " " + Text(c.threshold)));
        static IEnumerable<AnimatorState> States(AnimatorStateMachine m) => m.states.Select(s => s.state).Concat(m.stateMachines.SelectMany(s => States(s.stateMachine)));

        public static AnimatorController Run(string path, string animationsJson, Func<string, AnimationClip> clip)
        {
            var file = JsonUtility.FromJson<ClipFile>(File.ReadAllText(animationsJson)); var cfg = file.controller; if (cfg == null || cfg.states == null) throw new Exception(animationsJson + ": sem a secao controller");
            var c = AssetDatabase.LoadAssetAtPath<AnimatorController>(path);
            if (c == null)
            {
                if (File.Exists(path)) throw new Exception(path + " existe, mas a Unity nao conseguiu abrir. Nada foi alterado");
                Directory.CreateDirectory(Path.GetDirectoryName(path)); c = AnimatorController.CreateAnimatorControllerAtPath(path);
            }
            var imp = AssetImporter.GetAtPath(path); var mem = new Memory(); if (!string.IsNullOrEmpty(imp.userData)) JsonUtility.FromJsonOverwrite(imp.userData, mem); var B = new Book(mem);
            var names = cfg.states.Select(s => s.name).Concat(cfg.blendStates.Select(s => s.name)).ToHashSet();
            if (c.name != Path.GetFileNameWithoutExtension(path)) { c.name = Path.GetFileNameWithoutExtension(path); B.dirty = true; }
            if (c.layers.Length == 0) { c.AddLayer(cfg.layer); B.dirty = true; }
            // a camada pelo nome; renomeada, a que tem os estados; senao a primeira
            int layer = Array.FindIndex(c.layers, l => l.name == cfg.layer); if (layer < 0) layer = Mathf.Max(0, Array.FindIndex(c.layers, l => l.stateMachine != null && States(l.stateMachine).Any(s => names.Contains(s.name))));
            var sm = c.layers[layer].stateMachine; var had = States(sm).ToList(); AnimatorState Find(string n) => States(sm).FirstOrDefault(s => s.name == n);

            foreach (var p in cfg.parameters)
            {
                var type = (AnimatorControllerParameterType)Enum.Parse(typeof(AnimatorControllerParameterType), p.type, true); var own = c.parameters.FirstOrDefault(x => x.name == p.name);
                if (own != null && own.type != type) throw new Exception($"{path}: o parametro {p.name} precisa ser {type}; o jogo depende dele");
                // o jogo escreve nestes parametros: eles voltam mesmo se forem apagados
                if (own == null) { c.AddParameter(new AnimatorControllerParameter { name = p.name, type = type, defaultBool = p.@default }); B.dirty = true; }
            }

            AnimatorState start = null;
            AnimatorState Place(AnimatorState s, float[] at) { if (at == null || at.Length < 2) return s; var all = sm.states; for (int i = 0; i < all.Length; i++) if (all[i].state == s) all[i].position = new Vector3(at[0], at[1]); sm.states = all; return s; }
            foreach (var b in cfg.blendStates)
            {
                var s = Find(b.name); if (B.Missing("estado " + b.name, s != null)) { s = c.CreateBlendTreeInController(b.name, out _, layer); s.name = b.name; Place(s, b.position); }
                if (s != null && b.@default) start = s; if (s == null) continue;
                if (!(s.motion is BlendTree bt)) { B.notes.Add("estado com outro movimento, mantido: " + b.name); foreach (var k in B.old.Keys.Where(k => k.StartsWith(b.name + " / "))) B.now[k] = B.old[k]; continue; }
                if (bt.children.Length == 0) { bt.blendType = BlendTreeType.FreeformDirectional2D; bt.blendParameter = b.parameterX; bt.blendParameterY = b.parameterY; bt.useAutomaticThresholds = false; B.dirty = true; }
                void Child(string id, Vector2 pos, float time)
                {
                    string key = b.name + " / " + id; var motion = clip(id); var want = new ChildMotion { motion = motion, position = pos, timeScale = time, directBlendParameter = b.parameterX };
                    var ch = bt.children; int i = Array.FindIndex(ch, k => k.motion == motion);
                    if (i < 0) { i = Array.FindIndex(ch, k => k.motion == null && Text(k) == (B.old.TryGetValue(key, out var v) ? v : Text(want))); if (i >= 0) { ch[i].motion = motion; bt.children = ch; B.dirty = true; } }
                    if (B.Missing(key, i >= 0)) { bt.children = ch.Append(want).ToArray(); B.now[key] = Text(want); return; }
                    if (i >= 0 && B.Free(key, Text(ch[i]), Text(want))) { ch[i].position = pos; ch[i].timeScale = time; bt.children = ch; }
                }
                // cada clipe toca na velocidade em que o pe apoiado fica parado no chao: controle / naturalSpeed. speed 0 = na velocidade do proprio clipe
                Child(b.idle, Vector2.zero, 1);
                foreach (var q in b.sets) foreach (var x in file.animations.Where(x => x.naturalSpeed > 0 && x.id.StartsWith(q.prefix))) { float d = x.direction * Mathf.Deg2Rad, v = q.speed > 0 ? q.speed : x.naturalSpeed; Child(x.id, new Vector2(-Mathf.Sin(d), Mathf.Cos(d)) * v, v / x.naturalSpeed); }
                // clipe que saiu dos metadados: so sai daqui se o arquivo dele tambem saiu e ninguem mexeu no lugar dele
                foreach (var k in B.old.Where(k => k.Key.StartsWith(b.name + " / ") && !B.now.ContainsKey(k.Key))) { var left = bt.children.Where(x => x.motion != null || Text(x) != k.Value).ToArray(); if (left.Length < bt.children.Length) { bt.children = left; B.dirty = true; } }
                if (B.dirty) EditorUtility.SetDirty(bt);
            }
            foreach (var d in cfg.states)
            {
                var s = Find(d.name); if (B.Missing("estado " + d.name, s != null)) { s = sm.AddState(d.name); s.speed = d.speed; s.motion = clip(d.clip); B.now["velocidade " + d.name] = Text(d.speed); Place(s, d.position); }
                if (s != null && d.@default) start = s; if (s == null) { if (B.old.TryGetValue("velocidade " + d.name, out var v)) B.now["velocidade " + d.name] = v; continue; }
                if (s.motion == null) { s.motion = clip(d.clip); B.dirty = true; }
                if (B.Free("velocidade " + d.name, Text(s.speed), Text(d.speed))) s.speed = d.speed;
                if (B.dirty) EditorUtility.SetDirty(s);
            }
            if (start != null && !had.Contains(start)) sm.defaultState = start;

            foreach (var l in cfg.transitions)
            {
                // "param", "!param" ou "param>0.5"
                var when = (l.when ?? new string[0]).Select<string, (AnimatorConditionMode mode, float v, string p)>(w => w.Contains('>') ? (AnimatorConditionMode.Greater, float.Parse(w.Split('>')[1], CultureInfo.InvariantCulture), w.Split('>')[0]) : w[0] == '!' ? (AnimatorConditionMode.IfNot, 0f, w.Substring(1)) : (AnimatorConditionMode.If, 0f, w)).ToArray();
                string key = $"{l.from} > {l.to} [{string.Join(", ", when.Select(w => (w.mode == AnimatorConditionMode.IfNot ? "!" : "") + w.p + (w.mode == AnimatorConditionMode.Greater ? ">" : "")))}]";
                var a = Find(l.from); var b = Find(l.to); if (a == null || b == null) { if (B.old.TryGetValue(key, out var v)) B.now[key] = v; continue; }
                var t = a.transitions.FirstOrDefault(x => x.destinationState == b && x.conditions.Length == when.Length && when.All(w => x.conditions.Any(q => q.mode == w.mode && q.parameter == w.p)));
                var want = new AnimatorStateTransition { duration = l.duration, hasExitTime = l.exitTime >= 0, exitTime = Mathf.Max(0, l.exitTime) }; foreach (var w in when) want.AddCondition(w.mode, w.v, w.p); string text = Text(want); UnityEngine.Object.DestroyImmediate(want);
                void Fill(AnimatorStateTransition x) { x.duration = l.duration; x.hasExitTime = l.exitTime >= 0; if (l.exitTime >= 0) x.exitTime = l.exitTime; x.conditions = when.Select(w => new AnimatorCondition { mode = w.mode, threshold = w.v, parameter = w.p }).ToArray(); EditorUtility.SetDirty(x); }
                if (B.Missing(key, t != null)) { t = a.AddTransition(b); t.hasFixedDuration = true; Fill(t); B.now[key] = text; }
                else if (t != null && B.Free(key, Text(t), text)) Fill(t);
            }
            foreach (var k in B.old.Keys.Where(k => !B.now.ContainsKey(k) && !k.Contains(" / "))) B.notes.Add("saiu dos metadados, mantido no Animator: " + k);

            foreach (var n in B.notes) Debug.Log(path + ": " + n);
            if (B.dirty) { EditorUtility.SetDirty(c); AssetDatabase.SaveAssets(); }
            mem.keys = B.now.Keys.OrderBy(k => k, StringComparer.Ordinal).ToList(); mem.values = mem.keys.Select(k => B.now[k]).ToList(); string note = JsonUtility.ToJson(mem);
            if (imp.userData != note) { imp.userData = note; imp.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<AnimatorController>(path);
        }
    }
}
