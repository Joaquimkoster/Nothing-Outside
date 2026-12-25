#if UNITY_EDITOR
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using NothingOutside.Characters;
using NothingOutside.Map;
using NothingOutside.Player;
using NUnit.Framework;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace NothingOutside.Tests
{
    /// Walks through the map with the real character: inside every building, and against the borders.
    public class MapRouteTests
    {
        const string Scene = "Assets/Scenes/Prototype.unity";
        const string Routes = "Assets/Scripts/Tests/Play/MapRoutes.txt";
        const float Near = 0.35f, Patience = 1.5f;   // m from the point, s without getting closer

        [UnityTest, Timeout(600000)]
        public IEnumerator EveryRouteWorks()
        {
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(Scene, new LoadSceneParameters(LoadSceneMode.Single));
            yield return null;
            var player = Object.FindAnyObjectByType<PlayerCharacter>();
            player.GetComponent<PlayerController>().enabled = false;
            var me = player.Current.Mover;
            foreach (var camera in Camera.allCameras) camera.enabled = false;   // only the walking matters here
            var doors = Object.FindObjectsByType<MapDoor>();
            foreach (var door in doors.Where(d => d.name.StartsWith("Tapete") || d.name.StartsWith("Alcapao"))) door.Use();   // a hatch is opened before stepping on it
            var problems = new List<string>();
            Time.captureFramerate = 30;

            foreach (string line in File.ReadAllLines(Routes).Where(l => l.Contains('|')))
            {
                string name = line.Split('|')[0].Trim();
                var points = line.Split('|')[1].Split(' ', System.StringSplitOptions.RemoveEmptyEntries).Select(Point).ToArray();
                me.Teleport(points[0] + Vector3.up * 0.3f, Quaternion.identity);
                for (int i = 0; i < 15; i++) yield return null;

                int reached = 1;
                for (; reached < points.Length; reached++)
                {
                    float best = float.MaxValue, waited = 0;
                    while (Left(me, points[reached]) > Near && waited < Patience)
                    {
                        foreach (var door in doors)   // only when something is in the way: some doors are already open
                            if (waited > 0.3f && !door.IsOpen && (door.transform.position - me.transform.position).sqrMagnitude < 6f) door.Use();
                        Vector3 way = points[reached] - me.transform.position;
                        way.y = 0;
                        me.transform.rotation = Quaternion.LookRotation(way);
                        me.Direction = Vector2.up;
                        me.Running = way.magnitude > 3f;
                        yield return null;
                        float left = Left(me, points[reached]);
                        waited = left < best - 0.02f ? 0 : waited + Time.deltaTime;
                        best = Mathf.Min(best, left);
                    }
                    if (Left(me, points[reached]) > Near) break;
                }
                me.Stop();

                bool arrived = reached == points.Length;
                float height = arrived ? Mathf.Abs(me.transform.position.y - points[^1].y) : 0;
                if (arrived == name.Contains("(stop)")) problems.Add($"{name}: {(arrived ? "went through" : "stuck")} at point {reached} of {points.Length}, {me.transform.position}, touching {Touching(me)}");
                else if (arrived && height > 0.6f) problems.Add($"{name}: wrong height, {me.transform.position.y:F2} instead of {points[^1].y:F2}");
            }
            Time.captureFramerate = 0;
            Assert.IsEmpty(problems, string.Join("\n", problems));
        }

        static string Touching(CharacterMover me)
        {
            Vector3 p = me.transform.position;
            return string.Join(", ", Physics.OverlapCapsule(p + Vector3.up * 0.5f, p + Vector3.up * 1.5f, 0.45f, ~0, QueryTriggerInteraction.Ignore).Where(c => !c.transform.IsChildOf(me.transform)).Select(c => c.name));
        }

        static float Left(CharacterMover me, Vector3 point)
        {
            Vector3 d = point - me.transform.position;
            d.y = 0;
            return d.magnitude;
        }

        // Blender (x, y, z) is Unity (-x, z, -y)
        static Vector3 Point(string text)
        {
            var v = text.Split(',').Select(n => float.Parse(n, CultureInfo.InvariantCulture)).ToArray();
            return new Vector3(-v[0], v[2], -v[1]);
        }
    }
}
#endif
