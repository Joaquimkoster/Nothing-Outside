using System.Collections.Generic;
using System.IO;
using System.Linq;
using NothingOutside.Characters;
using NothingOutside.EditorTools;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace NothingOutside.Tests
{
    /// Runs for every character of the project: a new one is tested without changing this file.
    [TestFixtureSource(nameof(Everyone))]
    public class CharacterTests
    {
        static IEnumerable<string> Everyone() => CharacterBuilder.Names();

        readonly string who;
        GameObject prefab;
        CharacterOutfit one, other;

        public CharacterTests(string who) => this.who = who;

        [SetUp]
        public void Open()
        {
            prefab = AssetDatabase.LoadAssetAtPath<GameObject>(CharacterBuilder.PrefabPath(who));
            Assert.IsNotNull(prefab, "prefab");
            one = Object.Instantiate(prefab).GetComponent<CharacterOutfit>();
            other = Object.Instantiate(prefab).GetComponent<CharacterOutfit>();
        }

        [TearDown]
        public void Close()
        {
            Object.DestroyImmediate(one.gameObject);
            Object.DestroyImmediate(other.gameObject);
        }

        [Test]
        public void ConfigIsComplete()
        {
            var config = AssetDatabase.LoadAssetAtPath<CharacterConfig>($"Assets/{who}/{who}.asset");
            Assert.IsNotNull(config, "CharacterConfig");
            Assert.IsNotEmpty(config.id);
            Assert.AreSame(prefab, config.prefab);
            Assert.Greater(config.standingHeight, config.crouchingHeight);
            Assert.Greater(config.standingEyes, config.crouchingEyes);
            Assert.Greater(config.runSpeed, config.walkSpeed);
        }

        [Test]
        public void NothingIsMissing()
        {
            Assert.IsFalse(one.GetComponentsInChildren<Component>(true).Any(c => c == null), "missing script");
            foreach (var r in one.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Assert.IsNotNull(r.sharedMesh, r.name);
                Assert.IsNotNull(r.sharedMaterial, r.name);
                Assert.IsTrue(r.bones.All(b => b != null), r.name);
            }
        }

        [Test]
        public void EveryClipOfTheMetadataExists()
        {
            foreach (var clip in Clips().animations)
                Assert.IsTrue(File.Exists($"Assets/{who}/Animations/{clip.id}.fbx"), clip.id);
        }

        [Test]
        public void AnimatorHasWhatTheGameWrites()
        {
            var have = AssetDatabase.LoadAssetAtPath<AnimatorController>(CharacterBuilder.ControllerPath(who)).parameters.ToDictionary(p => p.name, p => p.type);
            foreach (var (name, type) in new[]
            {
                ("Speed", AnimatorControllerParameterType.Float), ("MoveX", AnimatorControllerParameterType.Float), ("MoveY", AnimatorControllerParameterType.Float),
                ("IsCrouching", AnimatorControllerParameterType.Bool), ("IsGrounded", AnimatorControllerParameterType.Bool), ("IsFalling", AnimatorControllerParameterType.Bool),
                ("IsLongFall", AnimatorControllerParameterType.Bool), ("JumpTrigger", AnimatorControllerParameterType.Trigger)
            })
            {
                Assert.IsTrue(have.ContainsKey(name), name);
                Assert.AreEqual(type, have[name], name);
            }
        }

        [Test]
        public void CompletingTheAnimatorAgainChangesNothing()
        {
            string copy = $"Assets/{who}_test.controller", source = CharacterBuilder.ControllerPath(who);
            try
            {
                AssetDatabase.CopyAsset(source, copy);
                AssetImporter.GetAtPath(copy).userData = AssetImporter.GetAtPath(source).userData;
                AssetDatabase.SaveAssets();
                CharacterBuilder.Controller(who, copy);
                string before = File.ReadAllText(copy);
                CharacterBuilder.Controller(who, copy);
                Assert.AreEqual(before, File.ReadAllText(copy));
            }
            finally { AssetDatabase.DeleteAsset(copy); }
        }

        [Test]
        public void EveryPresetCanBeWorn()
        {
            foreach (var preset in one.Presets.ToList())
            {
                var result = one.ApplyPreset(preset.id);
                Assert.IsTrue(result.ok, preset.id + ": " + result.reason);
                Assert.IsTrue(one.IsWearing(preset), preset.id);
            }
        }

        [Test]
        public void ClothesFallWithWhatHoldsThem()
        {
            var belt = one.Items.First(i => i.requires.Length > 0);
            string support = one.Items.First(i => belt.requires[0].anyOf.Any(t => WardrobeRules.Matches(t, i))).id;
            one.Wear(new[] { support });
            Assert.IsTrue(one.Equip(belt.id).ok);
            one.Unequip(support);
            Assert.IsFalse(one.IsEquipped(belt.id));
            Assert.IsFalse(one.Equip(belt.id).ok, "alone it is refused");
        }

        [Test]
        public void EachGarmentKeepsItsOwnState()
        {
            var jacket = one.Items.First(i => i.states.Any(s => s.id == "zipper") && i.states.Any(s => s.id == "hood"));
            one.Equip(jacket.id);
            string hood = one.GetState(jacket.id, "hood");
            string zipper = jacket.states.First(s => s.id == "zipper").values.First(v => v.id != one.GetState(jacket.id, "zipper")).id;
            Assert.IsTrue(one.SetState(jacket.id, "zipper", zipper).ok);
            Assert.AreEqual(hood, one.GetState(jacket.id, "hood"));
            one.Unequip(jacket.id);
            one.Equip(jacket.id);
            Assert.AreEqual(zipper, one.GetState(jacket.id, "zipper"), "comes back as it was");
        }

        [Test]
        public void CopiesDoNotShareAnything()
        {
            other.ApplyPreset(other.startPreset);
            string before = other.SaveState().ToJson();
            one.Wear(new string[0]);
            one.SetCondition("wetness", 0.5f);
            one.SetEquipment("Attach_Hand_R", "Flashlight");
            foreach (var part in one.Parts.Where(p => p.optional).ToList()) one.SetAppearance(part.id, "");
            Assert.AreEqual(before, other.SaveState().ToJson());
        }

        [Test]
        public void SavedStateComesBack()
        {
            one.ApplyPreset(one.Presets.Last().id);
            one.SetEquipment("Attach_Hand_R", "Flashlight");
            one.SetCondition("wetness", 0.4f);
            foreach (var part in one.Parts.Where(p => p.optional).ToList()) one.SetAppearance(part.id, "");
            string saved = one.SaveState().ToJson();
            Assert.IsTrue(other.RestoreState(CharacterState.FromJson(saved)).ok);
            Assert.AreEqual(saved, other.SaveState().ToJson());
        }

        [Test]
        public void StateOfSomebodyElseIsRefused()
        {
            var state = one.SaveState();
            state.character = "Somebody else";
            Assert.IsFalse(other.RestoreState(state).ok);
        }

        [Test]
        public void CutMeshesDoNotPileUp()
        {
            int Count() => Resources.FindObjectsOfTypeAll<Mesh>().Count(m => m.name.EndsWith("(recortado)"));
            var presets = one.Presets.Select(p => p.id).ToArray();
            for (int i = 0; i < presets.Length; i++) one.ApplyPreset(presets[i]);
            int limit = Count() + one.GetComponentsInChildren<SkinnedMeshRenderer>(true).Length;
            for (int i = 0; i < 100; i++) one.ApplyPreset(presets[i % presets.Length]);
            Assert.LessOrEqual(Count(), limit);
        }

        [Test]
        public void HidingTheHeadTouchesOnlyTheHeadOfThisOne()
        {
            var config = AssetDatabase.LoadAssetAtPath<CharacterConfig>($"Assets/{who}/{who}.asset");
            var a = Character.Create(config);
            var b = Character.Create(config);
            try
            {
                a.HeadHidden = true;
                int Hidden(Character c) => c.GetComponentsInChildren<SkinnedMeshRenderer>(true).Count(r => r.shadowCastingMode == UnityEngine.Rendering.ShadowCastingMode.ShadowsOnly);
                Assert.Greater(Hidden(a), 0);
                Assert.Less(Hidden(a), a.GetComponentsInChildren<SkinnedMeshRenderer>(true).Length);
                Assert.AreEqual(0, Hidden(b));
                Assert.AreEqual(Vector3.one, a.Head.localScale);
                a.HeadHidden = false;
                Assert.AreEqual(0, Hidden(a));
            }
            finally
            {
                Object.DestroyImmediate(a.gameObject);
                Object.DestroyImmediate(b.gameObject);
            }
        }

        [System.Serializable] class ClipFile { public Clip[] animations; }
        [System.Serializable] class Clip { public string id; }
        ClipFile Clips() => JsonUtility.FromJson<ClipFile>(File.ReadAllText($"Assets/{who}/Metadata/Animations.json"));
    }
}
