# NOTHING OUTSIDE

> The world ended. Life didn't.

A first-person psychological horror, survival, and life simulation game developed in Unity.

Two survivors inhabit an isolated property surrounded by infected creatures. As the outside world collapses, survival depends on resources, relationships, daily routines, and the ability to endure the unknown.

**Status:** In Development  
**Engine:** Unity 6 — Universal Render Pipeline  
**Language:** C#  
**Target Platform:** PC

---

## Story

One house. Two people. A collapsing world.

Thomas William Carter and Kate Victoria Crawford live together in an isolated property, attempting to maintain a relatively normal life despite the apocalypse. The player controls one of them.

As resources become scarce, external threats intensify, relationships deteriorate, and unexplained events begin to blur the boundary between reality and hallucination.

### Narrative Progression

- **Adaptation:** Establish a daily routine and become familiar with the property.
- **Deterioration:** Face scarcity, psychological distress, conflicts, and increasingly dangerous threats.
- **Collapse:** The infected invade the property, forcing the player to abandon the shelter.
- **Escape:** Gather essential resources, reach the vehicle, and escape into the unknown.

The game ends with the escape. No open-world exploration takes place afterward.

The characters' backstories and alternative outcomes remain under development.

---

## Core Design Principles

- Freedom of action.
- Autonomous characters.
- Resource scarcity.
- Dynamic relationships.
- Psychological horror.
- Emergent storytelling.
- Meaningful consequences.
- Immersive daily routines.

---

## Gameplay Mechanics

### Player

- First-person movement.
- Full-body visibility.
- Walking and running.
- Jumping and crouching.
- Environmental interaction.
- Inventory management.
- Health and physical condition.

### Survival

- Hunger and thirst.
- Sleep and exhaustion.
- Physical and psychological health.
- Resource collection and storage.
- Cooking and food preparation.
- Farming and gardening.
- Water collection.
- Animal care.
- Property maintenance.

### Psychological Horror

- Nightmares.
- Hallucinations.
- Ghostly apparitions.
- Unexplained sounds and movements.
- Isolation and paranoia.
- Psychological consequences.
- Dynamic horror events.
- Uncertainty between reality and perception.

### External Threats

- Infected creatures.
- Different enemy variations.
- Monstrous entities.
- Fence destruction.
- Property invasions.
- Potential encounters with other survivors.

### Radio Communication

A dedicated radio station allows the player to capture signals, interference, and transmissions from possible survivors.

The radio serves as a connection to the outside world, providing information, uncertainty, and narrative opportunities.

---

## Character Development

Both characters are original low-poly models designed for the game's retro visual identity, and either one can be played. They share the same scripts and tools but are fully independent: each has its own model, clothes, animations and state, and both can be in the scene at once. Clothing is modular: every garment follows the character's skeleton and can be changed at any time.

### Thomas William Carter

<p align="center">
  <img src="docs/images/thomas.png" width="800" alt="Thomas William Carter: full body, face and backpack">
</p>

### Kate Victoria Crawford

<p align="center">
  <img src="docs/images/kate.png" width="800" alt="Kate Victoria Crawford: full body, face and backpack">
</p>

<p align="center">
  <img src="docs/images/kate_outfits.png" width="800" alt="Kate's outfits: exploration, indoor, sleeping and summer">
</p>

### Specifications

| Property | Thomas | Kate |
|---|---|---|
| Height | Approximately 1.80 m | Approximately 1.65 m |
| Polygon count (without clothing) | 3,229 triangles | 3,325 triangles |
| Skeleton | 53 bones | 53 bones |
| Clothing | 19 items in 9 slots, 5 outfit presets | 19 items in 9 slots, 5 outfit presets |
| Textures | Pixelated, up to 256×256 | Pixelated, up to 1024×1024 |
| Walk / run / crouch | 3 / 5.5 / 1.5 m/s | 1.8 / 4 / 1 m/s |

Both use point-filtered textures, full-body first-person with an optional third-person view, FBX models and Blender sources.

The playable character and the clothes are chosen in the Inspector of the `Player` object, in the **Player Character** component.

### Current Animations

- Idle
- Walk, run and crouch walk, each in 8 directions
- Crouch enter, idle and exit
- Jump start, airborne and landing
- Fall

### Prototype Controls

| Input | Action |
|---|---|
| W A S D | Move |
| Left Shift | Run |
| Left Ctrl | Crouch (hold) |
| Space | Jump |
| Mouse | Look around |
| E | Use (doors, gates, hatch) |
| M | First / third person |
| Mouse wheel | Zoom (third person) |
| Right mouse button | Look around freely while walking (third person) |

The current model and animations are prototypes and will be refined throughout development.

### Companion Artificial Intelligence

The companion is designed as an autonomous character rather than a conventional NPC.

Planned capabilities:

- Independent daily routines.
- Individual personality.
- Personal needs and preferences.
- Emotional states.
- Memory of previous events.
- Secrets and personal history.
- Dynamic relationships.
- Autonomous decision-making.
- Environmental interaction.
- Reactive dialogue.

The proposed architecture combines state machines or utility-based AI, navigation, structured memory, and behavioral systems.

Language models may optionally be used for dialogue generation.

---

## World Design

The game takes place primarily within a fenced residential property.

### Proposed Property Dimensions

| Area | Dimensions |
|---|---|
| Entire property | 36 × 42 m |
| Main house | 16 × 12 m |
| Ground floor | 16 × 12 m |
| Second floor | 16 × 12 m |
| Basement and tunnels | 20 × 12 m |
| Attic footprint | 16 × 12 m |

Dimensions are provisional and may be adjusted during blockout and gameplay testing.

### Ground Floor

- Living room.
- Dining room.
- Kitchen.
- Entrance hall.
- Pantry.
- Staircase.

### Second Floor

- Two independent bedrooms.
- Two private bathrooms.
- Hallway.
- Staircase.

### Basement

- Storage rooms.
- Utility rooms.
- Restricted rooms.
- Unknown areas.
- Underground tunnels.

### Attic

- Storage areas.
- Boxes and abandoned objects.
- Hidden spaces.
- Potential narrative and horror events.

### Outdoor Areas

- Garage.
- Garden.
- Water well.
- Radio station.
- Chicken enclosure.
- Pig enclosure.
- Doghouse.
- Entrance courtyard.
- Vehicle gate.
- Perimeter fence.

---

## Scale and Proportions

All 3D assets must follow realistic proportions and consistent physical dimensions.

**1 Unity unit = 1 meter.**

Character height must range between 1.60 m and 1.80 m, using 1.70 m as the average production reference.

### Architectural Reference

| Element | Recommended Dimensions |
|---|---|
| Character | 1.60–1.80 m |
| Door | 2.10 × 0.90 m |
| Ceiling height | 2.80 m |
| Stair riser | 0.17 m |
| Perimeter fence | 2.50 m |
| Table | 0.75 m |
| Chair seat | 0.45 m |
| Kitchen counter | 0.90 m |
| Refrigerator | 1.80 m |
| Single bed | 0.90 × 1.90 m |
| Vehicle length | Approximately 4.30 m |

These dimensions are production references and may be adjusted during level design.

Every asset should be validated against a reference character inside Unity.

---

## Art Direction

The visual identity is inspired by the retro horror aesthetics of the PlayStation and PlayStation 2 eras, with *Stay Out of the House* as an atmospheric and artistic reference.

All characters, environments, and assets are intended to be original.

### Geometry

- Low-poly models.
- Realistic human proportions.
- Angular silhouettes.
- Simplified geometry.
- Recognizable objects.
- Minimal polygon density.
- Texture-based surface details.

### Textures

- Visible pixelation.
- Low-resolution textures.
- Muted natural colors.
- Aged wood.
- Rusted metal.
- Worn walls.
- Old fabrics.
- Dirt and surface imperfections.
- Minimal modern rendering effects.

### Recommended Texture Resolutions

| Asset Category | Resolution |
|---|---|
| Small objects | 64×64 or 128×128 |
| Medium objects | 128×128 or 256×256 |
| Furniture | 256×256 |
| Walls and floors | 256×256 or 512×512 |
| Characters | 256×256 or 512×512 |
| Vehicles | 512×512 |

### Atmosphere

The game emphasizes darkness, silence, isolation, environmental storytelling, unsettling sounds, and psychological discomfort.

Periods of tension should alternate with quiet moments of everyday life.

---

## Technical Pipeline

| Category | Technology |
|---|---|
| Game Engine | Unity 6 |
| Render Pipeline | URP |
| Programming Language | C# |
| 3D Modeling | Blender |
| Model Format | FBX |
| Texture Format | PNG |
| Animation | Unity Animator |
| Input | Unity Input System |
| Version Control | Git |
| Repository | GitHub |

### Asset Production Standards

- Consistent real-world scale.
- Applied object transformations.
- Properly positioned pivots.
- UV mapping for textured models.
- Point/Nearest texture filtering.
- Optimized geometry and materials.
- Simplified collision meshes.
- Independent meshes for interactive components.

Doors, drawers, vehicle parts, windows, and other interactive elements must be separated when required for gameplay.

Unity `.meta` files must be preserved in version control.

---

## Project Structure

    Nothing Outside/
    ├── ArtSource/              Blender sources (not imported by Unity)
    │   ├── Kate/  Thomas/      .blend + Metadata (clothes, outfits, clips)
    │   └── Map/                Map.blend + export_map.py
    ├── Tools/
    │   └── CharacterPipeline/  export, validation, tests and installation, shared by every character
    ├── Assets/
    │   ├── Kate/  Thomas/      one package per character: config, prefab, model, clips, textures
    │   ├── Map/                generated map
    │   ├── Scenes/  Settings/
    │   └── Scripts/
    │       ├── Characters/     movement, clothes, configuration
    │       ├── Player/         input, control, cameras
    │       ├── Map/            draw distances, doors, interaction
    │       ├── Editor/
    │       └── Tests/
    ├── Packages/  ProjectSettings/
    ├── docs/
    ├── CHANGELOG.md
    └── README.md

### Setup

1. Install Git LFS (`git lfs install`), then clone. Models, textures and `.blend` files come through LFS.
2. Open the folder with Unity 6000.7.1f1 and the scene `Assets/Scenes/Prototype.unity`.
3. Only to change models: Blender 5.x and Python 3.

| To | Run |
|---|---|
| Update a character after editing the `.blend` | `bash Tools/CharacterPipeline/make_unity.sh Kate` |
| Export the map | `blender -b ArtSource/Map/Map.blend --python ArtSource/Map/export_map.py`, then **Map > Build** in Unity |
| Test | **Window > General > Test Runner**, and `python3 Tools/CharacterPipeline/tests.py` |

Technical details, in Portuguese: `docs/Personagem_Camera_Roupas.md`.

---

## Development Roadmap

### Phase 1 — Player Prototype

- [x] Unity project setup
- [x] Prototype scene
- [x] First-person movement
- [x] Mouse camera
- [x] Running
- [x] Jumping
- [x] Crouching
- [x] Character collision
- [x] Prototype character model
- [x] Basic animation controller
- [x] Modular clothing prototype
- [x] Third-person view
- [ ] Animation refinement
- [ ] First-person body refinement
- [ ] Head bobbing
- [ ] Footstep sounds
- [ ] Object interaction

### Phase 2 — Environment

- [ ] Property blockout
- [ ] Main house
- [ ] Basement
- [ ] Attic
- [ ] Garage
- [ ] Garden
- [ ] Animal enclosures
- [ ] Radio station
- [ ] Fence and external environment

### Phase 3 — Survival Systems

- [ ] Inventory
- [ ] Hunger and thirst
- [ ] Day and night cycle
- [ ] Sleeping
- [ ] Cooking
- [ ] Farming
- [ ] Resource management
- [ ] Property maintenance

### Phase 4 — Artificial Intelligence

- [ ] Companion behavior
- [ ] Emotional systems
- [ ] Character memory
- [ ] Autonomous routines
- [ ] Animal behavior
- [ ] Infected behavior
- [ ] Dynamic relationships

### Phase 5 — Psychological Horror

- [ ] Nightmares
- [ ] Hallucinations
- [ ] Dynamic events
- [ ] Radio transmissions
- [ ] Psychological state
- [ ] Environmental storytelling
- [ ] Horror atmosphere

### Phase 6 — Narrative and Final Sequence

- [ ] Character backstories
- [ ] Narrative progression
- [ ] Property invasion
- [ ] Vehicle escape
- [ ] Final sequence

### Phase 7 — Optimization and Polish

- [ ] Final 3D assets
- [ ] Final textures and materials
- [ ] Lighting
- [ ] Sound design
- [ ] Performance optimization
- [ ] Accessibility
- [ ] Gameplay testing
- [ ] Mobile feasibility evaluation

---

## Open Design Questions

- Character personal histories.
- Duration of the daily cycle.
- Inventory and crafting rules.
- Combat mechanics.
- Origins of supernatural events.
- Final invasion triggers.
- Alternative outcomes.
- Performance and platform requirements.

---

## Developer

**Joaquim Köster**

Independent game development project.

[Portfolio](https://joaquimkoster.com)

---

*Nothing Outside — The world ended. Life didn't.*
