#if UNITY_EDITOR
using System.Collections;
using System.Linq;
using NothingOutside.Characters;
using NothingOutside.Player;
using NUnit.Framework;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace NothingOutside.Tests
{
    /// The real scene, in Play: who is controlled, how they move, and that nobody disturbs the other.
    public class PrototypeTests
    {
        const string Scene = "Assets/Scenes/Prototype.unity";

        PlayerCharacter player;
        PlayerController controller;

        [UnitySetUp]
        public IEnumerator Open()
        {
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(Scene, new LoadSceneParameters(LoadSceneMode.Single));
            yield return null;
            player = Object.FindAnyObjectByType<PlayerCharacter>();
            controller = player.GetComponent<PlayerController>();
            controller.enabled = false;   // the tests give the orders
            MakeRoom();
            yield return Seconds(0.5f);
        }

        // a floor of its own, far above the map
        static readonly Vector3 Away = new Vector3(0, 200, 0);
        void MakeRoom()
        {
            var floor = GameObject.CreatePrimitive(PrimitiveType.Cube);
            floor.transform.position = Away + Vector3.down * 0.5f;
            floor.transform.localScale = new Vector3(100, 1, 100);
            Physics.SyncTransforms();
            Me.Teleport(Away + Vector3.up * 0.1f, Quaternion.identity);
        }

        CharacterMover Me => player.Current.Mover;
        static IEnumerator Seconds(float time) { for (float end = Time.time + time; Time.time < end;) yield return null; }

        [UnityTest]
        public IEnumerator OneCameraAndOneListener()
        {
            Assert.AreEqual(1, Camera.allCameras.Length);
            Assert.AreEqual(1, Object.FindObjectsByType<AudioListener>().Count(l => l.isActiveAndEnabled));
            Assert.AreSame(player.Current, controller.Body);
            Assert.IsTrue(controller.playerCamera.IsChildOf(player.Current.transform));
            yield return null;
        }

        [UnityTest]
        public IEnumerator EverybodyWalksAtTheirOwnSpeed()
        {
            for (int i = 0; i < player.Characters.Count; i++)
            {
                player.Choose(i);
                yield return Seconds(0.3f);
                var config = player.Current.config;
                foreach (var (run, crouch, speed) in new[] { (false, false, config.walkSpeed), (true, false, config.runSpeed), (false, true, config.crouchSpeed) })
                {
                    Me.Teleport(Away + Vector3.up * 0.1f, Quaternion.identity);
                    Me.Direction = new Vector2(1, 1);
                    Me.Running = run;
                    Me.Crouching = crouch;
                    yield return Seconds(0.8f);
                    var v = Me.Velocity;
                    v.y = 0;
                    Assert.AreEqual(speed, v.magnitude, 0.1f, config.id);
                    Assert.IsTrue(Me.IsGrounded, config.id);
                    Me.Stop();
                    yield return Seconds(0.6f);
                }
            }
        }

        [UnityTest]
        public IEnumerator JumpReachesTheHeightOfTheConfig()
        {
            foreach (int frames in new[] { 60, 20 })
            {
                Time.captureFramerate = frames;
                Me.Teleport(Away + Vector3.up * 0.1f, Quaternion.identity);
                yield return Seconds(0.5f);
                Assert.IsTrue(Me.IsGrounded);
                float ground = Me.transform.position.y, top = ground;
                Me.Jump();
                for (float end = Time.time + 1.2f; Time.time < end;)
                {
                    yield return null;
                    top = Mathf.Max(top, Me.transform.position.y);
                }
                Time.captureFramerate = 0;
                Assert.AreEqual(player.Current.config.jumpHeight, top - ground, 0.04f, frames + " fps");
                Assert.IsTrue(Me.IsGrounded, "landed");
            }
        }

        [UnityTest]
        public IEnumerator StaysCrouchedUnderACeiling()
        {
            Me.Crouching = true;
            yield return Seconds(0.8f);
            var ceiling = GameObject.CreatePrimitive(PrimitiveType.Cube);
            ceiling.transform.position = Me.transform.position + Vector3.up * 1.8f;
            Physics.SyncTransforms();
            Me.Crouching = false;
            yield return Seconds(0.5f);
            Assert.IsTrue(Me.IsCrouching, "no room");
            Object.Destroy(ceiling);
            yield return Seconds(1f);
            Assert.IsFalse(Me.IsCrouching, "room again");
            Assert.AreEqual(player.Current.config.standingHeight, Me.GetComponent<CharacterController>().height, 0.01f);
        }

        [UnityTest]
        public IEnumerator SwitchingKeepsTheOtherAsTheyWere()
        {
            player.HideOthers = false;
            var first = player.Current;
            int next = (player.Chosen + 1) % player.Characters.Count;
            var second = player.Characters[next];
            second.Mover.Teleport(Away + new Vector3(3, 0.1f, 3), Quaternion.identity);
            first.Outfit.ApplyPreset("Summer");
            string clothes = first.Outfit.SaveState().ToJson();
            Vector3 place = first.transform.position;

            player.Choose(next);
            Me.Direction = Vector2.up;
            yield return Seconds(0.5f);

            Assert.AreSame(second, controller.Body);
            Assert.IsTrue(first.gameObject.activeInHierarchy && second.gameObject.activeInHierarchy);
            Assert.Less(Vector3.Distance(place, first.transform.position), 0.2f, "only the controlled one walks");
            Assert.Greater(Vector3.Distance(Away + new Vector3(3, 0.1f, 3), second.transform.position), 0.3f);
            Assert.AreEqual(clothes, first.Outfit.SaveState().ToJson());
            Assert.AreEqual(1, Camera.allCameras.Length);
            Assert.AreEqual(1, Object.FindObjectsByType<AudioListener>().Count(l => l.isActiveAndEnabled));
        }

        [UnityTest]
        public IEnumerator HiddenOthersSwapInTheSamePlace()
        {
            player.HideOthers = true;
            var first = player.Current;
            first.Mover.Teleport(Away + new Vector3(5, 0.1f, 0), Quaternion.Euler(0, 90, 0));
            yield return Seconds(0.3f);
            Vector3 place = first.transform.position;
            player.Choose((player.Chosen + 1) % player.Characters.Count);
            yield return null;
            Assert.IsFalse(first.gameObject.activeSelf);
            Assert.Less(Vector3.Distance(place, player.Current.transform.position), 0.1f);
            Assert.AreEqual(90, player.Current.transform.eulerAngles.y, 0.5f);
        }
    }
}
#endif
