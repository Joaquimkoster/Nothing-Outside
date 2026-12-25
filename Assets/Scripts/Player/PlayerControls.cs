using UnityEngine;
using UnityEngine.InputSystem;

namespace NothingOutside.Player
{
    /// The only place that reads keyboard and mouse. The keys are in Assets/Settings/Controls.inputactions (double-click to edit).
    [DefaultExecutionOrder(-100)]
    [DisallowMultipleComponent]
    public class PlayerControls : MonoBehaviour
    {
        const string Map = "Player";

        [SerializeField] InputActionAsset actions;

        InputActionMap map;
        InputAction move, run, crouch, jump, look, switchView, zoom, freeLook, use;

        public Vector2 Move => move.ReadValue<Vector2>();
        public bool Run => run.IsPressed();
        public bool Crouch => crouch.IsPressed();
        public bool Jump => jump.WasPressedThisFrame();
        /// Mouse movement since the last frame, in pixels.
        public Vector2 Look => look.ReadValue<Vector2>();
        public bool SwitchView => switchView.WasPressedThisFrame();
        /// Above zero: closer. Below: farther.
        public float Zoom => zoom.ReadValue<float>();
        public bool FreeLook => freeLook.IsPressed();
        public bool Use => use.WasPressedThisFrame();
        /// The key of "use", to show on the screen.
        public string UseKey => use.GetBindingDisplayString();

        void Awake()
        {
            map = actions.FindActionMap(Map, true);
            move = map.FindAction("Move", true);
            run = map.FindAction("Run", true);
            crouch = map.FindAction("Crouch", true);
            jump = map.FindAction("Jump", true);
            look = map.FindAction("Look", true);
            switchView = map.FindAction("SwitchView", true);
            zoom = map.FindAction("Zoom", true);
            freeLook = map.FindAction("FreeLook", true);
            use = map.FindAction("Use", true);
        }

        void OnEnable() => map.Enable();
        void OnDisable() => map.Disable();
    }
}
