using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

/// Press Tab to change clothes. Up/Down choose the line, Left/Right change it.
/// The arrow keys are used because the PlayerController locks the mouse.
[RequireComponent(typeof(ThirdPersonView))]
public class WardrobeMenu : MonoBehaviour
{
    public Key openKey = Key.Tab;

    class Row
    {
        public string label;
        public Func<string> value;
        public Action<int> change;
    }

    static readonly (string slot, string label)[] Slots =
    {
        ("Headwear", "Cabeça"), ("Outerwear", "Casaco"), ("UpperBody", "Camisa"),
        ("LowerBody", "Calça"), ("Footwear", "Calçado"), ("Hands", "Mãos"),
        ("Waist", "Cintura"), ("Back", "Costas"), ("Underwear", "Cueca")
    };

    public Canvas Canvas { get; private set; }

    private ThirdPersonView view;
    private ThomasOutfit outfit;
    private readonly List<Row> rows = new List<Row>();
    private int selected;
    private GameObject panel;
    private Text labels, values, hint;

    void Start()
    {
        view = GetComponent<ThirdPersonView>();
        outfit = GetComponentInChildren<ThomasOutfit>();

        if (outfit == null)
        {
            Debug.LogWarning("WardrobeMenu: no active ThomasOutfit under the player", this);
            enabled = false;
            return;
        }

        BuildUI();
    }

    void OnDestroy()
    {
        if (Canvas != null)
            Destroy(Canvas.gameObject);
    }

    void Update()
    {
        Keyboard keyboard = Keyboard.current;

        if (keyboard == null)
            return;

        if (keyboard[openKey].wasPressedThisFrame)
            view.SetWardrobe(!view.IsWardrobe);

        if (view.IsWardrobe)
        {
            BuildRows();

            if (keyboard.downArrowKey.wasPressedThisFrame) selected++;
            if (keyboard.upArrowKey.wasPressedThisFrame) selected--;
            selected = (selected + rows.Count) % rows.Count;

            int step = 0;
            if (keyboard.rightArrowKey.wasPressedThisFrame) step = 1;
            if (keyboard.leftArrowKey.wasPressedThisFrame) step = -1;

            if (step != 0)
            {
                rows[selected].change(step);
                BuildRows();
                selected = Mathf.Min(selected, rows.Count - 1);
            }
        }

        // Must run after ThirdPersonView has handled its key; it reads the state only
        Draw();
    }

    // ========================================
    // OPTIONS
    // ========================================

    void BuildRows()
    {
        rows.Clear();

        var presets = outfit.Presets.ToList();
        rows.Add(new Row
        {
            label = "Conjunto",
            value = () => { int i = presets.FindIndex(IsWearing); return i < 0 ? "Personalizado" : presets[i].displayName; },
            change = step =>
            {
                int i = presets.FindIndex(IsWearing);
                i = i < 0 ? (step > 0 ? 0 : presets.Count - 1) : Wrap(i + step, presets.Count);
                outfit.ApplyPreset(presets[i].id);
            }
        });

        foreach (var (slot, label) in Slots)
        {
            var options = outfit.Items.Where(i => i.slot == slot).ToList();
            if (options.Count == 0)
                continue;

            int Current() => options.FindIndex(i => outfit.IsEquipped(i.id));

            rows.Add(new Row
            {
                label = label,
                value = () => Current() < 0 ? "Nada" : options[Current()].displayName,
                change = step =>
                {
                    // Position 0 is "nothing"
                    int next = Wrap(Current() + 1 + step, options.Count + 1);
                    if (next == 0) outfit.Unequip(slot);
                    else outfit.Equip(options[next - 1].id);
                }
            });
        }

        if (outfit.IsEquipped("Jacket_Olive"))
        {
            rows.Add(new Row { label = "Zíper", value = () => outfit.jacketZipped ? "Fechado" : "Aberto", change = _ => outfit.SetZipped(!outfit.jacketZipped) });
            rows.Add(new Row { label = "Capuz", value = () => outfit.jacketHoodUp ? "Levantado" : "Abaixado", change = _ => outfit.SetHood(!outfit.jacketHoodUp) });
        }
    }

    static int Wrap(int i, int count) => (i % count + count) % count;

    bool IsWearing(ThomasOutfit.Preset p) =>
        outfit.Equipped.Count == p.items.Length &&
        p.items.All(outfit.IsEquipped) &&
        (!outfit.IsEquipped("Jacket_Olive") ||
         outfit.jacketZipped == p.jacketZipped && outfit.jacketHoodUp == p.jacketHoodUp);

    // ========================================
    // SCREEN
    // ========================================

    void Draw()
    {
        bool open = view.IsWardrobe;
        panel.SetActive(open);
        hint.gameObject.SetActive(open || view.IsThirdPerson);
        SetText(hint, open
            ? "↑ ↓ escolher    ← → trocar    Mouse girar    Roda zoom    Tab fechar"
            : "Mouse olhar em volta    Roda zoom    Botão direito olhar andando    Tab roupas    M primeira pessoa");

        if (!open)
            return;

        var left = new StringBuilder();
        var right = new StringBuilder();

        for (int i = 0; i < rows.Count; i++)
        {
            bool on = i == selected;
            left.AppendLine(on ? "<color=#FFD98A>" + rows[i].label + "</color>" : rows[i].label);
            right.AppendLine(on ? "<color=#FFD98A>< " + rows[i].value() + " ></color>" : rows[i].value());
        }

        SetText(labels, left.ToString());
        SetText(values, right.ToString());
    }

    static void SetText(Text text, string content)
    {
        if (text.text != content)
            text.text = content;
    }

    void BuildUI()
    {
        Canvas = new GameObject("Wardrobe Menu").AddComponent<Canvas>();
        Canvas.renderMode = RenderMode.ScreenSpaceOverlay;

        var scaler = Canvas.gameObject.AddComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1280f, 720f);
        scaler.matchWidthOrHeight = 1f;

        panel = new GameObject("Panel", typeof(Image));
        panel.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.65f);
        Place(panel, Canvas.transform, new Vector2(0f, 0.5f), new Vector2(40f, 0f), new Vector2(500f, 440f));

        SetText(MakeText(panel.transform, new Vector2(24f, 185f), 440f, 40f, 26), "Roupas");
        labels = MakeText(panel.transform, new Vector2(24f, -25f), 130f, 350f, 20);
        values = MakeText(panel.transform, new Vector2(150f, -25f), 340f, 350f, 20);

        hint = MakeText(Canvas.transform, Vector2.zero, 1100f, 30f, 18);
        Place(hint.gameObject, Canvas.transform, Vector2.zero, new Vector2(40f, 30f), new Vector2(1100f, 30f));
        Draw();
    }

    static Text MakeText(Transform parent, Vector2 position, float width, float height, int size)
    {
        var text = new GameObject("Text", typeof(Text), typeof(Shadow)).GetComponent<Text>();
        text.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        text.fontSize = size;
        text.lineSpacing = 1.25f;
        text.color = new Color(0.9f, 0.9f, 0.86f);
        text.raycastTarget = false;
        text.horizontalOverflow = HorizontalWrapMode.Overflow;
        text.verticalOverflow = VerticalWrapMode.Overflow;
        Place(text.gameObject, parent, new Vector2(0f, 0.5f), position, new Vector2(width, height));
        return text;
    }

    static void Place(GameObject go, Transform parent, Vector2 anchor, Vector2 position, Vector2 size)
    {
        var rect = (RectTransform)go.transform;
        rect.SetParent(parent, false);
        rect.anchorMin = rect.anchorMax = rect.pivot = anchor;
        rect.anchoredPosition = position;
        rect.sizeDelta = size;
    }
}
