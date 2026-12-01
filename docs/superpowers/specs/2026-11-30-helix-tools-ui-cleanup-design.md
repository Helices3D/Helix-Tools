# Helix Tools UI cleanup: design

*30 Nov 2026 · builds on [the UI audit](2026-11-30-helix-tools-ui-audit.md) · target: suite v1.6.0*

## Intent
The Helix Tools sidebar is busy. It has about 31 collapsible sections, 36 buttons, 47 settings and roughly 80 lines of help and status text, all behind at least two closed panels. The owner wants it "smoother and easier to use… as convenient and frictionless as possible."

Success means:
- the main action of every tool is one click away once its panel is open;
- nothing the tools can do today is lost;
- the panels stop explaining themselves in paragraphs.

The owner skipped the questions about which tools they use most, so every call below is marked as mine and listed at the end for veto.

## Goals
- Every tool follows the same **tool anatomy** (below), so learning one teaches the rest.
- Each tool keeps its main inputs, main action and one status line in view. Everything else sits behind one click.
- Remove duplicate controls, duplicate status lines and in-panel help.
- Fix the bugs that the audit found in the paths this redesign touches.
- Sidebar redraws stop scanning the whole scene.

## Non-goals
- New features. The exception is a few native entry points for Smart Empty.
- Changing how any tool computes its results.
- Changing distribution: standalone and suite installs both stay supported.
- Hiding tools automatically by context.

## Anti-goals (a failure even if it "works")
- A capability that exists today becomes unreachable.
- An existing `.blend`, shortcut or script breaks. Every operator `bl_idname` and every saved property name stays. Properties removed from the UI stay registered.
- A destructive or file-writing action gets easier to trigger by accident.

## Constraints
- Blender 5.2.2 to 5.2.3 (`blender_version_min = "5.2.2"`, `blender_version_max = "5.2.3"`). Tests use Python 3.13 and `bpy==5.2.2`.
- Each tool still installs and runs on its own. Shared code is mirrored into each package by `scripts/sync_updaters.py`.
- Section IDs stay in the form `helix_tools.<package>.<id>`, so open/closed state persists.
- No new third-party dependencies.

## Approaches considered
1. **Polish in place.** Trim text, fix labels and merge a few sections, keeping today's structure. It's cheap, but the depth and the seven different layouts stay.
2. **A shared tool anatomy with header actions** *(chosen)*. Every tool panel gets the same skeleton: header buttons, a main area that doesn't fold, at most two folded sections, and help moved to tooltips and docs. Rare actions move into a `⋯` menu. It removes most of the bulk, keeps the familiar Helix Tools tab, and can be tested with the existing layout tracer.
3. **Move each tool to its native Blender home** (Light Control into Light/Render properties, Cloth into Physics, and so on). This is the most "native" option, but it scatters the suite, breaks the single filter, and is the largest rewrite. Rejected. Only Smart Empty gets native menu entries, where the fit is obvious.

## The tool anatomy

```
▾ Tool Name                         [quick] [⋯] [?]   ← header, right-aligned (draw_header_preset)
   context line (what it will act on)
   2–4 essential inputs
   ┌──────────────────────────────┐
   │        Primary Action        │                    ← scale_y 1.25
   └──────────────────────────────┘
   one status line                         [i]        ← [i] only when there are details
   ▸ Options                                          ← closed; settings with good defaults
   ▸ <List> (N)                                       ← optional; the tool's items
```

**Rules**
- **R1 Header.** The right side of the header holds, in order: an optional *quick* action (undoable, never destructive), an optional `⋯` menu of rare or maintenance actions, and `?`, which opens the tool's docs section.
- **R2 Main area.** The main area is drawn straight onto the panel layout, with no box and no fold. It holds a context line, at most 4 inputs, the primary button, one status line, and at most one warning line when something needs attention.
- **R3 Sections.** At most two folded sections: `Options` (closed) and one list (open or closed per tool). Light Control is the exception and gets `Shadow Detail` and `Render Preset`.
- **R4 Help.** No help text in panels: no About sections, Quick Guide popups or caveat labels. Explanations go in tooltips and the `?` docs.
- **R5 Labels.** A button's visible text equals its operator's `bl_label`. Only state-dependent toggles are exempt, and each one is named in an allowlist.
- **R6 Safety.** Destructive or file-writing actions ask for confirmation and never sit in the quick slot.
- **R7 Speed.** Draw callbacks never walk `scene.objects` or collection trees. They read `scene_cache`.
- **R8 Native duplicates.** Don't repeat a datablock setting that Blender's Properties editor already shows, unless the tool applies it in bulk.

## Shared changes
- **Root panel opens by default.** Its header gets the filter (as today) and `?`, which opens the README. Tool panels stay closed by default.
- **One layout helper.** `shared/helix_updates/ui.py` replaces the 7 local copies (`_ui.py` ×6, which includes Hair's drifted copy, and Texture's `_layout.py`). The sync script mirrors it into every `_updates/`. The API is in the plan.
- **One scene cache.** `shared/helix_updates/scene_cache.py` gives draw code `scene_cache.get(scene, key, compute)`. It's invalidated on depsgraph, load, undo and redo events, and its lifecycle is tied to sidebar acquire and release.
- **Tests.** The layout tracer learns header presets, menus and popovers. The "every capability reachable" test then counts controls reachable through them.

## Target layouts

### Jump By Time
```
▾ Jump By Time                                   [?]
   Format       [ Sec + Frames | Timestamp ]
   Seconds [ 62 ]   Frames [ 15 ]     (or)  Time [ 00:01:02.500 ]
   Start Frame  [ 30 ]  [⊙]                     ⊙ = Align to Current Frame
   [        Jump to Time        ]
   → Frame 1905                    (or the specific error, e.g. "Frame rate must be above 0")
   ▸ Options   Scene Frame Rate ✓ / Frame Rate [24.000] · Outside Range [Allow | Clamp | Cancel]
```
- Remove the Jump Preview section.
- Align becomes an icon beside Start Frame.
- Errors are specific, and a frame-rate error is no longer reported as "Invalid time input".
- **Editing a time field jumps immediately when the result is valid.** Jumps no longer add undo steps.

### Smart Empty
```
▾ Smart Empty                                    [?]
   Bone: forearm.L              [ Head | Tail ]
   [       Add Smart Empty      ]
   ▸ Options   Display · Size · Suffix · Show Name · In Front
   ▸ Anchors (3)   Rig [ ▼ ][⊙]  [Hide] [Restore] · list · source line
```
- **Add never changes the scene's transform orientation.** The Local Axes toggle leaves the UI.
- Drop the "Show" scope: the list shows the chosen rig's anchors, or all anchors when no rig is chosen.
- Fix "1 tracked anchors".
- New native entries: Add ▸ Empty ▸ Smart Empty in Object Mode, and Smart Empty in the Pose Mode right-click menu.

### Camera Timeline Culler
```
▾ Camera Timeline Culler                         [?]
   Camera [ Camera ▼ ]                3 camera cuts
   Frames 1–240 · preview range
   [         Scan & Cull        ]
   12 objects culled  [ Show Full Scene ] [ Restore ]
   ▸ Options   Margin [5%] · Samples [2]
```
- **The range follows Blender's own preview-range toggle.** The Range dropdown leaves the UI.
- **Show Full/Culled now affects the viewport only, so renders stay culled until you click Restore.**
- Before a scan, check for frames without a camera, panoramic cameras and multiview. Show the reason in the panel and in the report, instead of a silent "0 hidden".
- Remove the About section. Fold "Last scan" into the status line.

### Light Control
```
▾ Light Control                               [⋯] [?]
   Lights [ Entire Scene | Collections ]       12 lights
     (Collections: list with + / −)
   [     Enable Eevee Shadows     ]
   Size   [ Area | Point | Spot | All ]
   Reduction [====== 2 stops ======]   25%
   [ Restore Sizes ]
   Scaled 12 lights                                [i]
   ▸ Shadow Detail   Preset · Filter · Detail Limit · Fixed Distance · Jitter · Extra Blur · Casting · [Apply Shadow Detail]
   ▸ Render Preset   Viewport Jitter · [Apply Render Preset] [Restore Render Settings] · Startup: [Save Startup File…] [Restore Startup File…]
   ⋯  Set Baseline · Refresh Targets · Minimum Size · Operation Details
```
- **Four panels become one.** The Source Size, Eevee Shadows and Render & Startup subpanels are removed.
- **Shadow detail always applies to the Lights scope.** The hidden "Targets" override is ignored.
- **Set Baseline is disabled while Reduction isn't 0,** with the message "Set Reduction to 0 first". This stops originals being overwritten.
- Refresh Targets at 0 stops only recounts lights. It no longer captures baselines or splits shared light data.
- Restore Startup's availability is cached, so redraws no longer read from disk.

### Hair Contact Culler
```
▾ Hair Contact Culler                         [⋯] [?]
 (no setup)
   Hair: Bob_Hair · 3 garments selected
   ✗ Hair must use Poly curves (Edit Mode › Curves › Set Curve Type › Poly)
   [      Build Hair Trim       ]                  disabled until every check passes
 (set up)
   Hair: Bob_Hair                       ✓ Trim built
   [     Rebuild Hair Trim      ]
   Viewport [ Full | Low | Hide ]   [ Show Original ]
   Strands [20%]                                    (Low only)
   ▸ Garments (3)   rows: name [viewport][render][×] · [Add Selected Garments]
   ▸ Options        Strand Root · Extra Clearance · last root detection
   ⋯  Check Saved Inputs · Remove Setup…
```
- **Every input check happens before Build is enabled:** Poly curves, radius attribute, one material, uniform scale, unshared data, one scene and view layer. The first failure is shown.
- The status is shown once.
- "Trim ready" becomes "Trim built". The old wording claimed freshness the tool can't check.
- Quick Guide leaves the UI, and `?` opens WORKFLOW.md.
- **Remove Setup asks for confirmation.**
- Version strings are unified at 0.5.0.

### Cloth Cache Manager
```
▾ Cloth Cache Manager                         [⋯] [?]
   8 of 10 cages · 3 baked · 1 outdated
   [        Cache to Bake       ]
   [ Reset Bakes… ]
   ▾ Bob (3)
      ☑ Cage_Shirt        ● Baked                [viewport][render]
      ☑ Cage_Skirt        ○ Unbaked · outdated   [viewport][render]
   ▾ Ungrouped (2)
   ▸ Options   Model for active cage [ ▼ ]
   ⋯  Check All · Uncheck All
```
- **One line per cage** (one line per modifier when there are several). The cache-info and frame-range lines are dropped; they are on the Physics tab.
- The "Cloth Objects" section, the Grouping list and About are removed.
- Batch actions give one summary report instead of one warning per cache.

### Texture Resolution
```
▾ Texture Resolution                          [⋯] [?]
   Textures ≥ [ 4000 ] px
   [  Create Half-Size Copies   ]
   Using [ Original | Half Resolution ]               (after the first run)
   Setup: 14 images · 1 skipped · 0 failed         [i]   (while running: "Preparing 3 of 14: wood_albedo (Esc to stop)")
   ⚠ Unsaved file: copies will go to Blender's user folder
   ▸ Options        Output Folder · Include Shared Resources
   ▸ Textures (14)  est. VRAM 3.1 GB → 0.8 GB · list · size pair
   ⋯  Refresh Statistics · Details
```
- **"Setup and Run" becomes "Create Half-Size Copies".**
- The memory table becomes one line at the top of the Textures section. The caveats move into tooltips.
- While running, progress shows "Preparing 3 of 14: wood_albedo (Esc to stop)".
- The report line keeps its skipped and failed counts.
- The About section is removed.

## Calls I made (veto any)
1. The root Helix Tools panel opens by default.
2. In-panel help (About sections, Hair's Quick Guide) is replaced by tooltips and `?` docs links.
3. Smart Empty stops changing the transform orientation. Local Axes and the Show scope leave the UI.
4. Smart Empty gets Add-menu and Pose right-click entries.
5. Camera Culler's range follows Blender's preview toggle, and Show Full/Culled is viewport-only.
6. Jump By Time jumps when you finish editing a time field, and jumps don't add undo steps.
7. Light Control becomes one panel, shadow detail always uses the Lights scope, and the startup-file actions move into Render Preset.
8. Texture's main button is renamed "Create Half-Size Copies".
9. Standalone and suite installs both stay. Operator IDs and saved properties don't change.
10. Version bump: suite 1.6.0, and each tool bumps its minor version.

## Left for later
- Shipping only the suite. That would delete 8 updater copies and the cross-package sidebar ownership code, but it changes how existing users install and update.
- Texture setup memory spike: a full float copy per original on every run.
- Old generated texture files are never cleaned up.
- Hair's freshness check ignores pose and transform.
- Smart Empty's list highlight is index-based.
- Pie menu and keymaps.
- Hiding tools automatically by context.
