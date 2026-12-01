# Helix Tools: UI audit

*30 Nov 2026 · Helices3D/Helix-Tools at `d1cb360` (suite v1.5.0, Blender 5.2.2–5.2.3)*

Every add-on's code, docs and tests were read in full. Line references (`file:line`) are to that commit and are relative to each add-on's folder. Findings marked *(medium)* or *(low)* are likely but not yet confirmed in a running Blender.

---

## How the sidebar works today

```
N-sidebar ▸ "Helix Tools" tab
└─ Helix Tools                ← closed by default · [filter] popover hides whole tools
   ├─ Jump By Time            ← every tool panel is closed by default
   ├─ Smart Empty
   ├─ Camera Timeline Culler
   ├─ Light Control  ├─ Source Size  ├─ Eevee Shadows  └─ Render & Startup
   ├─ Hair Contact Culler
   ├─ Cloth Cache Manager
   └─ Texture Resolution
        └─ boxed collapsible sections (layout.panel) inside each tool
```

- It takes **2 clicks before you see any control**, 3 for most secondary settings, and 4 for Light Control's startup actions.
- Nothing responds to context. All seven tools show in every mode, whatever you have selected.
- Tools can only be reached from the sidebar. There are no menu entries, shortcuts or pie menus, and in F3 search many operators have names that differ from their buttons.
- The filter (`shared/helix_updates/sidebar.py`) saves which tools are shown to `config/helix_tools/sidebar.json`. It works, but it's the only decluttering tool there is.

## At a glance

| Tool | What it's for | Main action | Sections | Buttons | Editable controls | Info lines (fully open) |
|---|---|---|---|---|---|---|
| **Jump By Time** | Jump the playhead to a time noted in an external video editor (lip-sync marks) | Jump to Time | 3 | 2 | 8 | up to 8 |
| **Smart Empty** | Drop a static empty at an object's or pose bone's current world position and rotation; track, hide and restore those helpers per rig | Add Smart Empty | 3 | 4 + 1 per list row | 9 | 3 |
| **Camera Timeline Culler** | Hide geometry the camera never sees across the animation, reversibly | Scan & Cull | 4 | 3 | 4 | up to 12 (+4 About) |
| **Light Control** | Turn on Eevee shadows in one click; shrink light sizes in "stops" from a saved baseline; render preset; startup file | Enable Eevee Shadows | 4 panels, 7 sections | 12 | 14 | 8 |
| **Hair Contact Culler** | Trim each hair strand at its first contact with a garment (geometry-nodes modifier) | Build Hair Trim | 5 | 6 + 1 per garment | 7 + 2 per garment | 7+ (+116-word guide) |
| **Cloth Cache Manager** | Turn played cloth caches into bakes, or reset bakes, across many cages at once, grouped by model | Cache to Bake | 4 + 1 per model group | 4 | 2 per cage + 2 per modifier | ~5 per cage (+6 About) |
| **Texture Resolution** | Make half-resolution copies of ≥4K textures and switch the scene between originals and copies | Setup and Run, then Original / Half | 5 | 5 | 3 | ~19 (7 of them About) |

**Totals:** about 10 panels, about 31 collapsible sections (plus one per cloth group), about 36 buttons, about 47 fixed editable controls, and roughly 80 lines of status, help and caveat text.

---

## Per-tool detail

### Jump By Time
**Purpose.** Converts an external timestamp to a Blender frame using an offset ("time zero = frame N") and the scene's frame rate (or an override), then moves the playhead there.

**Workflow**
1. Set the Start Frame offset once, or calibrate it: open Timeline Mapping and click Align to Current Frame.
2. Pick a format.
3. Type the time.
4. Click Jump.

**On screen**
- **External Time** (open): Format (Seconds + Frames / Elapsed Timestamp) · Seconds + Extra Frames, or Timestamp · Start Frame · "Target frame: N" · **Jump to Time**.
- **Timeline Mapping** (closed): Align to Current Frame · Scene Frame Rate toggle · Frame Rate override · Outside Range (Allow / Clamp / Cancel).
- **Jump Preview** (closed): Target frame (again) · requested/outside note · current frame · elapsed time.

**Friction**
- The offset defaults to **30**, not the scene's start frame (`__init__.py:123`), so first results are off.
- Calibration is buried in a closed section.
- Pressing Enter doesn't jump.
- The target is shown twice, worded differently (`:300` vs `:324`).
- The specific error only appears in the collapsed Preview. The main section says "Invalid time input" even for frame-rate errors (`:306`).
- "Start Frame" is easy to confuse with Blender's scene Frame Start.
- Every jump adds an undo step (`:211`) *(medium)*.

**Overlaps Blender:** the current-frame field (which already accepts typed math), Output frame rate, and the timeline's seconds display.

### Smart Empty
**Purpose.** Creates an empty with no parent or constraint at the evaluated world transform of the active object or pose bone (head or tail), for use as a Damped Track or Copy Location/Rotation target. Records the source object, rig and bone so helpers can be listed, selected, hidden and restored per rig. It does not add the constraint itself.

**Workflow**
1. In Object Mode, make an object active; or in Pose Mode, select a bone.
2. Click Add.
3. Later, choose a rig to list its anchors and Hide/Restore them.

**On screen**
- **Create Anchor** (open): context label · Head/Tail (Pose Mode only) · **Add Smart Empty**.
- **Anchor Options** (closed): Display, Size, Suffix, Show Name, In Front, Local Axes.
- **Tracked Anchors** (open): Rig + Use Active Rig · Hide / Restore · Show (Selected Rig / All) · count · list (5 rows, select icon per row) · source label.

**Friction**
- Add always drops you into Object Mode with the empty active (`:337-366`). Making the next bone anchor means re-selecting the rig, entering Pose Mode and picking a bone.
- Add also silently changes the Rig, Show and list selection (`:382-387`).
- **Local Axes changes the scene's transform orientation on every Add and never restores it** (`:366`).
- The six Anchor Options are one-time preferences but are stored per scene, so every new file resets them.
- Hide/Restore act on the rig whatever "Show" is set to. Object anchors can't be bulk-hidden at all.
- "1 tracked anchors" (`:599`).

**Bugs:** the list highlight is an index into `scene.objects` and can jump to the wrong object when objects are added or removed *(medium)*. Every redraw walks all scene objects *(medium)*.

**Overlaps Blender:** Shift+A ▸ Empty, the Empty and Viewport Display properties, the transform-orientation selector, the Outliner, and H / Alt+H.

### Camera Timeline Culler
**Purpose.** Samples the camera (including marker camera cuts) across the timeline or preview range. Moves objects whose bounds never intersect any sampled view into a hidden `CAMERA CULLED | Outside View` collection. Fully reversible.

**Workflow:** check the camera → Scan & Cull → compare Full vs Culled → Restore Collections.

**On screen**
- **Camera Scan** (open): Camera · Range (Scene Timeline / Preview Range) · "Frames s–e" · "Up to N samples" · camera-cut count · up to 2 warnings · **Scan & Cull**.
- **Sampling Options** (closed): Margin (%), Samples.
- **Results** (open after a scan): culled count · "Showing culled/full" · Show Full/Culled toggle · Restore Collections.
- "Last scan …" line, which can't be collapsed.
- **About** (closed): 4 lines.

**Friction**
- **It silently does nothing** if any sampled frame has no camera, or the camera is panoramic, or multiview is on. It reports "Hidden 0 objects" with no reason (`:210, :416-423`).
- "Resolve existing results first" doesn't say how.
- The Full/Culled toggle also flips *render* visibility, so leaving it on Full silently turns culling off for renders (`:519`).
- Preview Range uses stale preview values when the preview range is turned off *(medium)*.
- The same control has different names on the button, in F3 search and in the docs: Margin, Frame Margin, tolerance.

**Overlaps Blender:** Scene ▸ Camera, the timeline range, the Outliner collection toggles, and Cycles' Simplify ▸ Camera Culling (Cycles-only, per frame).

### Light Control (Light Size and Shadow Control)
**Purpose**
1. **Enable Eevee Shadows:** one click switches to Eevee, turns on scene shadows, and turns on shadow casting for every light in scope.
2. **Source Size:** shrinks Area, Point and Spot sizes in "stops" (each stop halves the size), always from a baseline saved per light, so changes never compound.
3. Optionally, bulk-applies Eevee shadow-detail settings.
4. Optionally, applies a suggested Eevee render preset (reversible) and backs up and saves the startup file.

**On screen** (4 panels)
- **Light Control**
  - Target Lights: Include (Entire Scene / Collections) · collection list with +/− · "N lights in scope" · **Enable Eevee Shadows** · Refresh Targets.
  - Operation Details, always shown.
- **Source Size**
  - Light Type · Reduction (Stops) · "Requested scale %" · Minimum Size.
  - Saved Sizes: Set Baseline · Restore Sizes.
- **Eevee Shadows** (closed)
  - Shadow Detail: Preset, Filter, Detail Limit, Fixed Distance, Shadow Jitter, Extra Blur.
  - Apply Shadows: Targets, Casting, Apply.
- **Render & Startup** (closed)
  - Eevee Render Preset: 2 info lines · Viewport Jitter · Switch to Suggested Render Preset · Restore Render Settings · "Reversible" note.
  - Blender Startup: Back Up & Save Startup · Restore Startup.

**Friction**
- **Three overlapping scope controls**: Include, Targets, and the Light Type filter.
- **Two ways to apply shadows**: the quick button ignores the Targets and Casting settings (tests:323-353).
- **Three actions that switch the engine to Eevee.**
- **Three separate Restore buttons**: sizes, render settings and startup.
- Collections scope takes three steps, and each one resets Reduction to 0 (`:329`).
- Refresh Targets is in Target Lights, but it is a sizing action.
- Viewport Jitter looks like a live toggle but only feeds the preset.
- 7 of 12 operators have names in F3 search that differ from their buttons (e.g. "Capture Current Sizes" vs "Set Baseline").
- The section title changes with the dropdown.

**Bugs**
- **Set Baseline while a reduction is active makes the reduced size the new "original".** Restore can then never get back to the true size (tests:147-158).
- **Refresh Targets at 0 stops still captures baselines**, and can split shared light data into "(Light Control)" copies (`:245-304`).
- **When Enable Eevee Shadows changes nothing, it doesn't roll back those data copies** (`:719-725`) *(medium)*.
- **The Restore Startup poll reads from disk on every redraw**, and each panel walks all scene objects (`:1083, :1182`) *(medium)*.
- **Save Startup changes the current scene's render settings with no Undo.**

**Overlaps Blender:** Light Properties ▸ Shadow, Render Properties (engine, shadows, viewport jitter), File ▸ Defaults ▸ Save Startup File, and each light's own Size/Radius.

### Hair Contact Culler
**Purpose.** Trims fitted native hair (CURVES) from the first contact with a garment through the tip, keeping the root side, for one representative pose.
- Contacts are computed in Python (garment BVH plus an exact tapered swept-sphere test against triangles) and cached as `hcx_<uuid>_*` attributes on the hair.
- A generated geometry-nodes modifier then trims live.
- Settings are stored on a hidden "Hair Culling Settings" empty in the scene's master collection.

**Workflow**
1. In Object Mode, select the hair plus 1–31 garment meshes.
2. Build.
3. Compare with Show Original. If the wrong end survives, set Strand Root to First or Last and rebuild.
4. Choose Full / Low / Hide detail.
5. Rebuild after any pose or fit change.
6. Maintenance ▸ Remove Setup restores the original hair.

**On screen:** two states.
- **Before a setup:** Hair Trim (hair name, Build, readiness message) · Garments (echo of the selection) · Quick Guide.
- **After a setup:**
  - Hair Trim: name · Rebuild · status.
  - Garments: one box per garment with ✕, Viewport and Render switches · Add Selected Garments · Strand Root.
  - Viewport Preview: Show Original · Full / Low / Hide · Strands %.
  - Advanced (closed): Extra Clearance · last root detection.
  - Maintenance (closed): status again · Check Saved Inputs · Remove Setup · Quick Guide.

**Friction**
- **Build looks enabled and then fails** on requirements it only checks at build time: POLY curve type (Blender's default is Catmull-Rom), explicit radius attribute, a single material, uniform scale, unshared hair data, one scene and view layer (`:131-150, :254-280`).
- The docs give only a Python fix for the curve type.
- **"Trim ready" stays green after pose or transform changes**, because the fingerprint hashes original data, not the evaluated pose (`:108-128`).
- Status shows up to three times.
- Strand Root sits under Garments even though it's a hair setting.
- Remove Setup has no confirmation.
- Edits made in the modifier panel are silently overwritten by a 0.5 s timer.
- Version numbers disagree: the code says 0.5.0, PROVENANCE and WORKFLOW say 0.2.1, and the error text says "0.2".

**Performance:** a change to any object marks everything dirty, and the next tick re-hashes all hair and garment data in Python *(medium-high)*.

### Cloth Cache Manager
**Purpose.** One place to turn played in-memory cloth caches into bakes (so scrubbing doesn't re-simulate) or reset bakes, across many cages. Cages are grouped by the model or rig they deform (detected from Mesh/Surface Deform and rig membership), with a manual Model override.

**Workflow**
1. Object Mode.
2. Check the cages (all are checked by default).
3. Play from the simulation start.
4. Cache to Bake.
5. Scrub freely.
6. To redo: Reset Bakes, confirm, replay.

**On screen**
- **Batch Cache Actions:** count · **Cache to Bake** · **Reset Bakes** · hint.
- **Cloth Objects:** Check All / Uncheck All.
- **One section per model group.** Per cage: checkbox + name. Per modifier: viewport/render toggles · Baked/Unbaked (· outdated) · Blender's cache info · "Frames s–e".
- **Grouping** (closed): every cloth object again, each with a Model field.
- **About:** 6 lines.
- **Preferences:** "Show Reset Warning".

**Friction**
- **This is the bulkiest panel. It grows by about 5–7 lines per cage**: 10 cages comes to about 50 labels and 30 controls with default settings.
- Collapsing "Cloth Objects" doesn't fold the groups, which are drawn beside it rather than inside it.
- New cloth objects are silently included in Reset.
- Every skipped cache produces its own warning, flooding the status bar.
- Group collapse state resets when a model is renamed.
- The status line duplicates Blender's own cache info.

**Overlaps Blender:** Physics ▸ Cloth ▸ Cache already has Current Cache to Bake, Free Bake, Bake All Dynamics and the same info string. The modifier header has the viewport/render toggles.

### Texture Resolution
**Purpose.** For heavy scenes, writes real half-size copies (PNG, or EXR for float images) of every scene-referenced image whose longer side is at least 4000 px. Repoints all references at the copies and remembers each pair, so you can switch back instantly. Originals are never modified.

**Workflow**
1. Setup and Run. This is modal; Esc stops it.
2. Switch between Original and Half Resolution.
3. Run Setup again after adding or changing textures.
4. Keep `helix_texture_variants/` with the project.

**On screen**
- **Resolution** (open): Min Size (px) · **Setup and Run** · Original / Half · status line + Details.
- **Settings** (closed): Output Folder · Include Shared Resources.
- **Sizes & Images** (closed): count · read-only list · size pair.
- **Estimated Memory** (closed): Refresh Statistics · 3×2 table · 3 totals · 2 caveat lines.
- **About** (closed): 7 lines.

**Friction**
- **An unsaved .blend silently writes the copies into Blender's user-data folder.** The project then isn't portable, and nothing warns you.
- Shared materials are skipped unless a checkbox in a closed section is ticked, and the reason only shows in the Details popup.
- "Setup and Run" doesn't say what it does, and it uses the same icon as Refresh.
- The report line drops the skipped and failed counts.
- "Potential VRAM reduction" is effectively always about 75%.
- The Original/Half buttons show their pressed state from a snapshot, so after a manual edit they can be wrong.

**Bugs**
- Setup has no Undo flag while Switch does.
- **Every Setup copies each original into a full float array** before checking whether its pair is still valid. That's about 4 GiB per 16K texture.
- Any image with missing pixels turns every run into a warning.
- A pair can't be untracked, and old generated files are never cleaned up.
- The progress label is computed but never shown.

**Overlaps Blender:** Simplify ▸ Texture Limit (Cycles, render-time only, no files) and Preferences ▸ Viewport ▸ Texture Limit. This tool differs: it works with every engine and with exports, is chosen per scene by threshold, and also cuts decoded RAM.

---

## Problems shared across tools

1. **Too many layers.** The root panel, every tool panel, and many sections all start closed. Reaching any control takes at least two clicks.
2. **Too many sections.** About 31 collapsible headers in total. Several sections hold only one or two controls (e.g. Cloth's "Cloth Objects", Light's "Saved Sizes").
3. **Help text inside the panels.** About sections (Camera 4 lines, Cloth 6, Texture 7), the Hair Quick Guide (116 words), the Texture memory caveats, and the Light preset notes. This belongs in tooltips or the online docs.
4. **The same status shown more than once.** Jump's target, Hair's status, Camera's culled count and state, Cloth's counts, and Texture's track count all appear in two or three places.
5. **Rarely used settings sit next to the main actions,** and many simply repeat controls Blender already has next to the data (light shadow fields, empty display, cloth cache info, modifier toggles).
6. **Names don't match.** Button text differs from the operator name in F3 search and the docs: Light 7 of 12, Camera 2 of 3, Cloth 2 of 3, Jump 1 of 2, Hair 1 of 6.
7. **Requirements only show up when something fails.** Hair's input rules, Texture's unsaved-file folder and shared-material skip, Camera's silent "0 hidden".
8. **Redraws scan the scene.** Light, Smart Empty, Camera and Cloth walk scene objects on every redraw, and Hair re-hashes on a timer. In big scenes this makes the sidebar feel laggy.
9. **No way in except the sidebar.** There are no entries in the Add or Pose menus, the timeline header, the Physics or Light properties, or the right-click menus, and no keymaps or pie menu.
10. **Duplicated code makes every UI change expensive.** The updater and sidebar are copied identically 9 times, and `_ui.py` 6 times (Hair's copy has drifted). Supporting both standalone and suite installs needs preflight conflict checks, migration docs, and the same operator IDs in both builds.

## Environment notes
- Every manifest requires Blender **5.2.2–5.2.3**. This Mac has **5.2.1** (`/Applications/Blender 2.app`), so the current release won't install here.
- Tests run headless with Python 3.13 and the `bpy==5.2.2` wheel (`docs/development.md`). CI runs the same checks and builds the release ZIPs.
- The Blender MCP (Blender Lab `blender-mcp`) is set up for Claude Code. It can take screenshots of the real panels once Blender 5.2.2 is running with Online Access on.
