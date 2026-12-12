# LP Cracks Toolkit

Version 0.3.3 | Created by [Aisjam](https://aisjam.com.au/)

LP Cracks Toolkit generates stress cracks, recursive Y fractures, lightning cracks, chipped corners, damaged edges and surface pits on existing solid meshes. It uses seeded Boolean cutters, not textures, sculpting or displacement. The original mesh remains unchanged until you choose to bake a copy.

## Install

Blender 4.2 or newer. Tested in Blender 4.3.2.

**[Download LP_Cracks_Toolkit_0.3.3.zip](https://github.com/Aisjam/blender-lowpoly-cracks-toolkit/raw/refs/heads/main/releases/LP_Cracks_Toolkit_0.3.3.zip)**. Install this ZIP directly; the GitHub source archive is not the recommended extension installer.

This is the continuation of Stonewright v0.3.0. Uninstall or disable the former add-on before enabling LP Cracks Toolkit; legacy operator IDs and saved object settings are retained to preserve compatibility with existing scenes.

1. Open Edit > Preferences > Get Extensions.
2. Open the top-right menu and choose Install from Disk.
3. Select the LP Cracks Toolkit ZIP and enable it if needed.
4. In the 3D View, press N and open the LP Cracks Toolkit tab.

## Quick start

1. Select a closed, manifold mesh in Object Mode. Apply scale (Ctrl+A > Scale) for predictable physical proportions.
2. Choose Light, Weathered or Ruined. Presets change the controls; they do not immediately alter the mesh.
3. Under Crack Shape, choose Wrap Across Surfaces as Path Mode if you want cracks to follow connected faces. Increase Length until the crack reaches the corners, then click Generate / Refresh Damage.
4. Adjust the controls and refresh, or press the seed refresh icon to generate a variation.
5. Use Create Baked Copy for a mesh with actual geometry and no modifiers. The original remains at the same position, so move or hide one of the two before exporting.

## Buttons

| Button | Function |
|---|---|
| Light | Subtle cracks and chipping |
| Weathered | Moderate cracks, edge wear and a surface pit |
| Ruined | Larger fractures, chips and pits |
| Structure Scatter | Mixed crack patterns with spaced density-based placement and absolute dimensions; disables block-relative chips/pits |
| Seed refresh icon | Choose a new seed and regenerate active mesh |
| Generate / Refresh Damage | Rebuild damage on the active object |
| Generate Selected | Use the active object's settings on all selected supported mesh objects; copy the settings to successful targets |
| Cutters | Toggle the active object's Boolean cutter visibility for manual editing |
| Clear | Remove LP Cracks Toolkit Boolean modifiers and unused owned cutters |
| Repair Solid Copy | Create a separate cleaned copy of the source before damage (weld coincident vertices, fill open boundaries and recalculate normals); original preserved |
| Create Baked Copy | Make a separate mesh from all enabled evaluated modifiers, at the source position |

## Controls

| Control | Meaning |
|---|---|
| Seed | Repeatable random pattern |
| Vary by Object | Combine the seed with the object name for unique variation across objects; turn this off for matching patterns |
| Crack Type | Stress, recursive Y Fracture, Lightning or seeded Random mix |
| Placement | Face Based chooses faces; Spaced Surface scatters roots across the whole mesh using area-weighted triangle samples and minimum-distance rejection |
| Surface Filter | All, walls, upward or downward faces (local normals) |
| Count Mode | Fixed root count or density per square local Blender unit, available in Spaced Surface mode |
| Density | Target roots per square local unit; actual count depends on spacing and limits |
| Minimum Spacing | Minimum 3D distance between root centers, not the full fracture paths |
| Count | Requested roots per mesh (0–64) |
| Path Mode | Single Plane (legacy) or Wrap Across Surfaces (traces over connected mesh faces) |
| Max Corner Angle | Maximum allowed angle between adjacent surface normals, e.g. 135° allows 90° corners |
| Corner Crossings | Maximum non-coplanar face transitions per trace direction or branch; does not count coplanar triangulation edges |
| Crack Dimensions | Relative to mesh/face or absolute local Blender units |
| Length Variation | Random multiplier around target length |
| Direction | Angle in the selected face's tangent plane |
| Direction Randomness | 0 uses the specified angle; 1 covers all angles |
| Tip Thickness | Thickness/depth ratio at tapered endpoints |
| Branch Iterations | 0 = trunk only; 1 = Y; up to 4 recursive levels |
| Branch Angle | Half-angle of the split |
| Angle Variation | Randomness of branch direction |
| Split Probability | Likelihood of splitting at each eligible tip |
| Length Falloff | Length multiplier per branch generation |
| Thickness Falloff | Width and depth multiplier per branch generation |
| Length | Relative to the chosen face extent along the crack direction; values over 1 can run beyond the face |
| Width | Cutter width relative to the shortest local bounding dimension |
| Depth | Groove depth relative to the shortest local bounding dimension |
| Jaggedness | Side-to-side variation in the crack |
| Segments | Number of longitudinal sections |
| Corner Chips | Maximum number of detected corners to chip |
| Edge Chips | Maximum number of detected sharp edges to damage |
| Size | Chip radius relative to shortest local bounding dimension |
| Depth Factor | Thickness of the chip cutter |
| Sharp Edge Angle | Minimum dihedral angle for detecting edges/corners |
| Pits: Count | Number of shallow angular surface pits |
| Pits: Size | Pit radius relative to shortest local bounding dimension |
| Cut Material Slot | Optional existing 1-based material slot for new cut faces. Zero uses the first slot. |

## Structure scattering workflow

1. Select a closed building section, wall, or a joined mesh containing closed stone modules. Apply object scale.
2. Click Structure Scatter. It sets Spaced Surface, density-based placement, Random pattern, 2 Y iterations, Wrap Across Surfaces, and absolute dimensions.
3. Use Fixed Count or Density. Use Minimum Spacing to control crowding. Set Walls to start roots on vertical surfaces. In Wrap mode the paths can continue onto adjacent horizontal faces.
4. Set Length, Width and Depth in absolute local units, then adjust direction, jaggedness, and taper.
5. Choose Y Fracture to use branching exclusively. Each iteration can split every eligible branch; 0/1/2/3/4 iterations have up to 1/3/7/15/31 paths respectively. Reduce Split Probability for irregular branching.
6. Generate / Refresh Damage. A bounded scatter may place fewer roots if spacing is too restrictive. A 64-root or 128-crack-path safety cap may also limit results; a warning reports the actual root count. Reduce iteration depth or density for heavier structures.

Spacing uses Euclidean distances between root centers, not geodesic surface distances or the outer crack edges. Cracks may cross/overlap, especially when longer than spacing. Single Plane retains the original planar behavior. Wrap Across Surfaces walks over shared mesh edges and transports the path direction into the next face; works for convex and concave corners and supported crack patterns, including Y branches. It will not trace across gaps or separate/unwelded parts. Generate Selected scatters independently per object; join closed modules for consistent spacing, and weld connected surfaces into a closed solid for continuous paths. Surface Filter controls starting faces, not future transitions.

## Workflow for game assets

Use a simple closed block as the source; avoid unnecessary subdivisions before damage. Add a second material slot if you want darker cut faces. Apply damage before assigning final gradient UVs (fresh cut faces have no authored gradient UVs); for best results remap the evaluated/baked mesh with your gradient mapping tool. Select only the baked mesh when exporting to Horizon Studio, Unity or other game engines. Exporter-specific validation and triangulation are recommended.

## Implementation and limitations

- Crack cutters are closed triangulated, tapered angular V-groove wedges. Recursive Y branches overlap their parent cuts for connected geometry; small angular junction facets are normal. Lightning uses alternating lateral offsets.
- Corner and edge chips use irregular low-poly faceted volume cutters.
- Pits use shallow faceted volume cutters.
- The original base mesh determines placement; Boolean modifiers are appended after existing modifiers. For a heavily altered base, bake the shape-changing modifiers before generating damage.
- Counts are requested maxima, not guaranteed visible marks. Cuts can overlap or extend beyond the mesh. Corner and edge counts depend on detected topology. Each root may generate several separate Boolean paths.
- Works best on outward-facing, closed architectural solids. Surface-following mode traces triangulated source faces with mitered V-groove sections and Exact Boolean self-intersection handling. Concave shapes, sharp vertices, thin shells, extreme widths or dense intersecting cuts can still challenge Boolean evaluation. When Repair validation is enabled, cutter volumes and the evaluated damage are checked, failing cuts are retried with more robust Boolean settings and repaired solid spans where possible, and any remaining hole-producing cuts are skipped. New open or non-manifold edges prevent baking; if no valid cut remains, the previous damage is restored. This does not prevent intentional through-cuts where the requested depth exceeds the local wall thickness.
- Existing UVs are preserved where possible by Blender's Boolean evaluator, but new faces need UV work. Material indices can be selected for new faces.
- This is static surface/edge damage rather than physics destruction or fracture simulation; it does not automatically create separate rubble pieces.
- The source is intentionally retained and cutters are hidden in the viewport/render by default. Manual edits to cutters are lost upon Refresh.
- Many exact Boolean modifiers can be expensive on dense meshes. Use baked copies for export.

## Development

The extension source and Blender manifest live at the repository root. Build the installable Blender extension with `python3 build_zip.py`. Run each test with `blender --background --factory-startup --python-exit-code 1 --python tests/test_damage.py`, replacing the script path for the other tests. The demo generation script is in `examples/make_demo.py`.

## v0.3.3 — selectable Boolean solvers and fast generation

**Boolean & Validation** offers independent controls:

| Boolean Solver | Use |
|---|---|
| Float / Fast | Default. Fast floating-point solver (Float on newer Blender versions, Fast on older ones). |
| Exact | General-purpose solver for complex intersections. Can be slower. |
| Manifold | Fast solver for suitable manifold solids when supported by the installed Blender. Older versions fall back to Float/Fast and report a warning. |

| Validation | Behavior |
|---|---|
| Off (Fast) | Default. Build every planned cutter without running the topology validator or iterative Boolean repair. |
| Report Only | Inspect the evaluated result once; warn if faults are detected, without discarding cutters. |
| Repair (Slow) | Run the v0.3.1–0.3.2 solid/cutter checks and retries, potentially using Exact for a failing cut and omitting unrecoverable cutters. |

Select a solver and validation mode, then Generate / Refresh Damage. Keep validation Off while iterating; choose Report Only when inspecting a final result, or Repair for strict topology checks. Off and Report Only deliberately do not guarantee watertight results. The original crack/path budgets still apply.

## v0.3.2 — source geometry

The source is evaluated with existing non-damage modifiers enabled, and LP Cracks modifiers temporarily disabled. This supports a flat source with an existing Solidify modifier. A true flat plane has no volume; add Solidify before generating cracks.

In Repair mode, **Preserve Existing Openings** (enabled by default) compares the positions and types of pre-existing edge/winding faults against the Boolean result. Existing faults may remain; new faults are rejected. Turn this off for closed-only input. Baked copies that retain source openings are explicitly warned as not watertight.

If source normals, duplicate vertices or boundary holes prevent a good result, use **Source Geometry → Repair Solid Copy**. This makes a separate evaluated, cleaned solid with the same settings, leaves the original mesh unchanged, hides the original in the current viewport to avoid overlap, and selects the copy. The copy closes boundary openings, so inspect it before using Generate / Refresh Damage. The original can be unhidden from the Outliner. Automatic repair cannot fix every overlapping/internal-face defect.

## v0.3.1 — cutter solidity and Boolean repair

- Reject open or zero-volume cutter meshes before they reach the Boolean stack.
- Check the evaluated target for open/non-manifold edges and inconsistent winding, retry failing cuts with the Exact solver's hole-tolerant option, and attempt a closed convex-span repair for persistent folded wrap cutters.
- Keep valid damage and skip unrecoverable cuts. Refuse to bake an open result.
- Refresh existing objects with **Generate / Refresh Damage** to rebuild their v0.3.0 cutters.

## Validation

Headless Blender 4.3.2 tests: nine preset/seed combinations on cubes; deterministic refresh; non-manifold edge count; positive smaller volume; baked copy equivalence; clearing restores base; batch generation and per-object variation; duplicate clearing isolation. Y iterations 0–4 across five seeds each, stress/lightning/random pattern tests, 8-unit wall scatter with area density and distance checks, surface filtering, seeded repeatability, manifold bake and branch probability. Wrap mode tested across sixty cube pattern/seed combinations and twenty stepped-solid pattern/seed combinations, with convex and concave traversal, angle cutoff, baking and deterministic regeneration. A thin stepped cornice regression checks the generated cutter volumes, evaluated edges and baked result in Exact/Repair mode. Fast-mode regression verifies all 34 planned cutters remain, bypasses both topology validators, checks the solver choices against the host RNA, and verifies Report Only never drops a cutter. Source-geometry regression covers inconsistent face winding, a Solidify modifier on a flat plane, preserving existing openings, and safe repair and bake copies. Blender 5.x has not been tested.
