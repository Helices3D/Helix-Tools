# Usage and migration

Download the [complete Helix Tools suite](https://github.com/Helices3D/Helix-Tools/releases/latest/download/helix_tools.zip)
to install all seven tools once, or choose individual ZIPs from the
[README's tool list](../README.md). Install your chosen ZIPs through
**Preferences → Get Extensions → Install from Disk** in **Blender 5.2.2 LTS**,
then enable the installed extensions. The complete suite is one extension;
individual tools are separate extensions that each work independently.
Open the 3D Viewport sidebar (`N`), choose the **Helix Tools** tab, and expand
the **Helix Tools** panel.

Before enabling the suite, disable all individual Helix tool extensions. When
switching back to individual installs, disable the suite first. Both choices use
the same saved scene settings, object tracking, and operator names, so existing
projects and shortcuts continue to work. Keep only one enabled copy of each tool.
Versioned ZIPs are also available on the
[releases page](https://github.com/Helices3D/Helix-Tools/releases).

Save a backup of an existing `.blend` before upgrading. When installing a
replacement ZIP manually, disable the previous copy before enabling its
replacement: original operator names are preserved so existing shortcuts and
scripts continue to work. Do not run both copies simultaneously. Existing scene
settings and light baselines are retained;
upgrading does not attempt to guess which ordinary empties were created by the
old Smart Empty version.

## Sidebar

All installed, enabled Helix tools share one collapsible **Helix Tools** panel.
It starts open; individual tool panels start closed, so expand the tool you want
to use. The header of the **Helix Tools** panel has a filter button, which opens a
checklist: tick the tools you want shown and untick the others. Only tools from
enabled extensions appear in this checklist. Next to it, `?` opens the
[README](../README.md). Even with every tool hidden, the header and filter remain
available so you can show them again.

These checkboxes only show or hide controls. They do not uninstall or disable
extensions, change scene settings, or stop existing texture, physics, hair, or
lighting effects. Visibility choices are saved automatically in Blender's user
configuration directory and apply across projects, restarts, and both standalone
and suite installations.

Every tool panel has the same layout. Its header ends with an optional **⋯** menu
of rare or maintenance actions and a `?` button that opens that tool's section in
this guide. Below the header, the main area shows what the tool will act on, its
essential inputs, the main action and one status line. A closed **Options**
section holds settings with good defaults, and some tools add one list section.
Collapsing a section only hides its controls and does not change the tool's
settings or results. There is no help text in the panels: hover over a control
for its explanation, or press `?`.

## Updates

In **Preferences → Add-ons**, expand an enabled Helix extension and click
**Check for Updates**. The check covers all enabled Helix extensions: the full
suite updates as one package, while individual installations update their enabled
tools in place. It does not install extra standalone copies alongside the suite
or change your installation choice.

Newer versions are downloaded from the latest public, stable
[GitHub release](https://github.com/Helices3D/Helix-Tools/releases/latest), verified,
and installed automatically using Blender's extension installer. Source changes
on `main`, draft releases, and prereleases are not update targets. An extension
with an equal or newer installed version is left alone. Enable Blender's
**Allow Online Access** preference to use the check.

The optional **Check on Startup** setting is off by default. Enable it to check
and install updates once per Blender session when Blender opens. Installation
waits until playback and rendering stop. The check runs outside Blender's main
process so downloading does not block the interface.

Older releases without **Check for Updates** need one manual ZIP upgrade before
these controls become available.

After installation, a **Restart Blender** notice appears. Save any open work and
restart Blender yourself to load the new code; the updater does not close Blender
or restart it automatically. Enabled state and saved tool settings are preserved.
Downloads are temporary and cleaned up when the check or installation finishes.
Backup ZIPs of replaced packages remain in Blender's extension user storage.
If installation fails, the updater automatically reinstalls the previous package
using Blender's extension installer. If that recovery also fails, the error report
includes the exact backup ZIP path for manual recovery through **Install from
Disk**. Updates do not overwrite your startup scene or save your current
`.blend` file.

## Jump By Time

Use this for lip-sync landmarks noted in another video editor, or for navigating
to editing-time equivalents in a Blender animation. The panel header has a `?`
button that opens this section.

**Main area**

- **Format** chooses **Sec + Frames** or **Timestamp**.
- **Seconds** and **Extra Frames** accept elapsed whole seconds plus extra frames. Frame
  overflow is allowed without losing frames at fractional rates.
- **Timestamp** accepts `SS.mmm`, `MM:SS.mmm`, or `HH:MM:SS.mmm`, including
  negative values. These are elapsed timestamps, not SMPTE/drop-frame labels.
- **Start Frame** (the starting-frame offset) is the Blender frame corresponding to
  time zero in the external clip or timeline segment. For example, at 30 fps an
  offset of 100 maps 2 seconds + 5 frames to Blender frame 165. The eyedropper
  button beside it is **Align to Current Frame**: enter an external timestamp,
  place Blender's playhead at the matching moment, and click it to calibrate.
- **Jump to Time** moves the playhead. The status line below it shows the
  destination frame, or the specific problem.

**Options** (closed by default): **Scene Frame Rate** (or a fractional **Frame
Rate** override, using `fps / fps_base` otherwise) and **Outside Range**, which
allows (**Allow**), clamps (**Clamp to Range**), or cancels (**Cancel Jump**) a jump that lands outside the scene's frame range.
Its last line reads the current frame back as external time with the frame rate
in use, for example "Frame 1905 = 00:01:02.500 · 30 fps" (Start Frame 30); it is
left out while the frame rate is unusable.

**Behavior**

- Editing a time field in the sidebar jumps immediately when the result is valid.
  The **Jump to Time** button does the same on demand.
- Jumps add no undo steps.
- Errors are specific. A frame-rate problem says so (for example "Frame rate must
  be above 0") instead of reading "Invalid time input".
- With **Outside Range** set to **Cancel Jump**, a jump past the range leaves the playhead
  where it was and the status reads "jump cancelled".

Conversion rounds elapsed time to the nearest whole frame; exact half frames round
away from zero. The integer offset is then added. This prevents repeated rounding
from changing the mapping when calibrating around frame zero.

## Smart Empty

Select an object, or enter Pose Mode and select a bone, then create a Smart Empty.
It captures the evaluated world position and rotation at the current frame, has
no live constraint or parent, and becomes the selected object in Object Mode.
Display size stays separate from object scale so the new anchor has unit transform
scale. The `?` header button opens this section.

**Main area**

- A context line names the active object, or the active bone with a **Head | Tail**
  switch (bone helpers use the head by default).
- **Add Smart Empty** creates the helper. Add never changes the scene's transform
  orientation, and the panel has no orientation setting.
- Two native entry points do the same thing: **Add ▸ Empty ▸ Add Smart Empty** in
  Object Mode, and **Add Smart Empty** in the Pose Mode right-click menu.

Use the helper as a target for a bone's **Damped Track** constraint, or leave it
fixed as a reference for **Copy Location** / **Copy Rotation**. The tool creates
helpers; it does not add those bone constraints automatically. Moving the source
later does not move the captured helper.

**Options** (closed): **Display**, **Size**, **Suffix**, **Show Name** and
**In Front**.

**Anchors (N)** (closed) manages the helpers. Each one records its source object,
rig, and bone. Object pointers and bone identifiers preserve associations across
renaming and saved `.blend` files. Deleted sources remain visibly identifiable as
missing rather than being silently reassigned. Read-only linked bones use name
tracking when an identifier cannot be stored. Copied bones with ambiguous
identifiers are shown explicitly rather than silently reassigning existing anchors.

- The list shows the chosen rig's anchors, or all anchors when no rig is chosen.
  The **Rig** field has an active-armature shortcut button beside it. A new bone
  anchor chooses its rig; a new object anchor clears a chosen rig so it is listed.
- Highlight a row to see its source line; the select button activates the helper.
- **Hide** affects the current view layer's viewport visibility; it does not
  disable rendering. **Restore** respects helpers that were already hidden before
  the tool hid that rig. Both buttons need a rig chosen. Helpers for other rigs and
  ordinary scene empties are left alone.
- Read-only linked helpers are skipped because their hide/restore metadata cannot
  be saved locally; local helpers created for a linked rig are still supported.

## Camera Timeline Culler

Set a scene camera or camera-cut markers, then scan. An object is kept if its
evaluated bounds intersect any sampled camera view. A margin expands the camera
border to retain borderline geometry. The scan restores the current frame and
camera afterwards. The `?` header button opens this section.

**Main area**

- **Camera** picker, with the number of camera-cut markers beside it.
- A **Frames** line showing the range. The range follows Blender's own
  preview-range toggle: with the preview range on, the preview range is scanned
  (the line says "preview range"); otherwise the scene's frame range is.
- **Scan & Cull** runs the scan. A scan that cannot run says why in the panel and
  in the report instead of reporting "0 hidden": no camera on some frames in the
  range, a panoramic camera, multiview, or a start frame after the end frame. The
  "no camera" check follows Blender's marker camera switching: before the first
  marker, the first marker's camera is used.
- After a scan the status line gives the number of objects culled and the last
  scanned range, with **Show Full Scene / Show Culled Scene** and **Restore
  Collections** beside it.

**Options** (closed): **Margin** and **Samples** (samples per frame).

Culled geometry is grouped for reversible hiding. **Show Full Scene / Show Culled
Scene** affects the viewport only: renders stay culled until you click **Restore
Collections**, which restores the original collection memberships and visibility.
Results saved by an older version while showing the full scene had renders
unculled too; the next **Show Culled Scene** culls renders again.
Collection and scene references make restoration durable across renaming and
saving/reopening the project.

The tool retains unsupported, ambiguous, linked, shared-scene, or unbounded
instanced geometry conservatively. Finite sampling can miss fast motion between
samples; motion blur, procedural render geometry, reflections, shadows, and
indirect lighting can require objects outside the camera. Inspect renders before
keeping culling enabled, and increase sampling/margin where needed.

## Hair Contact Culler

Use this on fitted native hair in a representative pose. In Object Mode, select
one supported hair **CURVES** object and **1–31 garment MESH objects** in any order.
Open **Helix Tools → Hair Contact Culler**, then click **Build Hair Trim**. Each
strand keeps its root-side bends up to the first radius-aware garment contact; the
entire tail beyond it is removed. The `?` header button opens
[WORKFLOW.md](../addons/hair_contact_culler/WORKFLOW.md), the full guide.

**Before a setup exists**, the panel shows the hair object and the number of
garments selected. **Build Hair Trim** stays disabled until every input check
passes, and the first problem is shown in the panel:

- the hair must use **Poly** curves (Edit Mode › Curves › Set Curve Type › Poly);
- a radius attribute;
- one material;
- uniform scale;
- unshared curve data;
- one scene and one view layer.

**After a setup exists**, the panel shows the hair object and a **Trim built**
status, **Rebuild Hair Trim**, the **Viewport** switch (**Full / Low / Hide**, with
**Strands (%)** for Low) and **Show Original**. "Trim built" means the trim has been
built, not that it is current: rebuild after changes to pose, garment fit, hair,
radii, root direction, or clearance, because saved contacts do not find new
collisions on every animation frame.

- **Garments (N)** (closed) lists each garment with its **viewport** and **render**
  switches and a remove button. A garment row reads "(no viewport trim)", "(no
  render trim)" or "(no trim)" when its visibility switches mean it contributes
  nothing there. **Add Selected Garments** extends the setup; rebuild afterwards.
- **Options** (closed): **Strand Root** and **Extra Clearance**, plus the last
  build's summary ("Last build: N / M strands trimmed") and the last root
  detection summary. **Auto** infers each root from the attachment surface, then
  endpoint thickness, then stored point order. If the wrong end survives, choose
  **First point** or **Last point** and rebuild.
- The **⋯** menu holds **Check Saved Inputs** and **Remove Setup**, available once
  the selected hair has a setup. Remove Setup asks for confirmation, then restores
  the authored groom.

**Full / Low / Hide** control viewport detail. Renders use Full retained strand
detail and the separate garment **Render** switches. **Show Original** affects
only the viewport. Garment visibility also controls its trim contribution.

The initial release supports editable sampled POLY hair, fixed topology, explicit
point radii, one material, uniform world scale, and one scene/view layer.
See the [quickstart](../addons/hair_contact_culler/README.md) and
[workflow and input limits](../addons/hair_contact_culler/WORKFLOW.md).

## Light Size and Shadow Control

Open **Helix Tools → Light Control**. It is one panel with a **⋯** menu and `?`
in its header, a main area, and two sections, **Shadow Detail** and **Render
Preset**.

**Main area**

- **Lights** chooses **Entire Scene** or **Collections** (a list with add and
  remove buttons; child collections are included) and shows the light count.
- **Enable Eevee Shadows** enables the scene's shadow switch and shadow casting on
  every included light type, using the current shadow-detail values. It works
  immediately with the defaults. On another renderer the button reads **Use Eevee
  & Enable Shadows** and also switches the scene to Eevee. It leaves other
  render-quality settings alone and supports Blender Undo. Lights outside the
  target scope keep their shadow settings.
- **Size** chooses **Area**, **Point**, **Spot** or **All** (the option formerly
  called "Area, Point, Spot"). This filter affects resizing only.
- **Reduction** (in stops) with its percentage. One stop halves
  dimensions/radius; two stops produce one quarter. Scaling always uses a saved
  baseline, so repeated updates do not compound. Rectangle/ellipse aspect ratios
  and a positive size floor are preserved. Sun angular size is excluded; Spot cone
  settings remain unchanged.
- **Restore Sizes** returns lights to their saved baselines.
- A status line, with an **Operation Details** button when something was skipped.

**⋯ menu**: **Set Baseline**, **Refresh Targets**, **Minimum Size**, and
**Operation Details**.

- Baselines are captured automatically and saved in the `.blend`. **Set Baseline**
  sets a new baseline from the current source sizes, and is disabled unless
  Reduction is 0 ("Set Reduction to 0 first"), so scaled sizes can never overwrite
  the originals. After changing a light's type or area shape, use **Set Baseline**
  again at Reduction 0; until then that light is skipped, and **Operation
  Details** says so.
- **Refresh Targets** handles objects moved between collections. At Reduction 0,
  it and the slider only restore lights that already have a baseline; they never
  capture new baselines or split shared light data. At 0, a baseline below
  **Minimum Size** is restored exactly.
- Changing the target scope restores previously controlled sizes and resets
  reduction.

**Shadow Detail** (closed): **Preset**, **Filter**, **Detail Limit**, **Fixed
Distance**, **Jitter**, **Extra Blur** (available when Jitter is on) and
**Casting**, then **Apply Shadow Detail**. Shadow detail always applies to the
Lights scope above; there is no separate target override. The manual **Casting →
Keep Existing** default preserves each light's casting choice; Enable Eevee Shadows
explicitly turns casting on for its targets. **Detailed** and **Crisp Detail** are
starting presets, not guaranteed render-quality improvements. Absolute shadow
resolution is unavailable for Sun lights. **Fixed Distance** anchors the
local-light detail limit one Blender unit from the light, instead of adapting to
screen coverage.

**Render Preset** (closed): **Viewport Jitter**, **Apply Render Preset**,
**Restore Render Settings**, and the **Startup File** actions **Save Startup File**
and **Restore Startup File**.

**Apply Render Preset** switches the current scene to Eevee and applies 128 render
samples, 64 viewport samples, 4 shadow rays, 12 shadow steps, 2 GB of shadow
memory, and 1 GB of volume-probe memory. It also enables shadows, high-quality
normals, 16× anisotropic filtering, GPU compositing with automatic precision, and
automatic viewport pixel size. **Viewport Jitter** controls jitter during viewport
interaction. This is reversible: **Restore Render Settings** returns the affected
settings to their values before the first switch. Reapplying the preset keeps that
original snapshot. The snapshot is saved in the `.blend`; unrelated scene settings
are left alone. The suggested values are a starting point for iteration and can
increase memory use and render time.

**Save Startup File** and **Restore Startup File** ask for confirmation first;
Restore's confirmation names what it returns to (Blender's factory startup or the
backup file).
Saving applies the preset and stores the entire current scene and layout, including
its objects, as Blender's startup file. Prepare the scene you want for new projects
first. An existing `startup.blend` is copied to a uniquely named
`startup.helix-tools-backup-*.blend` beside it and verified before replacement.
The result shows the backup path. Restoring puts that file back for future startups
while keeping the backup. If no custom startup existed, it returns to Blender's
factory startup instead. Neither action reloads or changes the currently open scene.

Repeated saves keep the original startup restore point and create an additional
safety backup each time. Automatic restoration refuses to replace a startup file
saved again outside this tool; the saved backup can still be restored manually.
If you explicitly save through the tool again after such an outside change, that
changed startup becomes the new restore point. Blender's user preferences and
the current project's `.blend` file are not saved by these actions.

Scoped operations isolate shared light datablocks where an excluded object would
otherwise change. Linked/read-only targets are skipped with details. A light
object itself shared across scenes remains the same object, so changes to that
included object can affect all its scenes. Disabling the add-on does not restore
sizes automatically; use **Restore Sizes** when you want the original appearance.

## Cloth Cache Manager

Use this to control cloth physics cages and other objects using Cloth modifiers
from one panel, rather than clicking through each cage. Unbaked simulations
usually need sequential playback from their simulation start; jumping ahead can
produce incorrect motion or expensive simulation updates. Play from that start
(often frame 0, depending on the cache range) through the animation frames you
need, then preserve the simulated data with **Cache to Bake** before
navigating those frames.

Open **Helix Tools → Cloth Cache Manager** in Object Mode. The header has a **⋯**
menu and `?`.

**Main area**

- A summary line: checked cages out of all cages, baked, and outdated counts.
- **Cache to Bake** and **Reset Bakes**, both for the checked cages.
- One line per cage (or one line per Cloth modifier when a cage has several):
  a checkbox, the cache status, and viewport/render switches. Cache info and the
  frame range are on Blender's Physics tab. The checklist is independent of
  Blender's object selection; checked objects are included by default, and their
  choices are saved in the `.blend`.
- Cages sit in collapsible groups for the models they affect. Groups follow
  deformation links such as Mesh Deform and Surface Deform, then combine meshes
  belonging to the same rig. A cage affecting multiple models appears once under
  **Shared Models**; unattached cages appear under **Ungrouped**. Collapsing a
  group does not exclude its checked cages from batch actions.

**Options** (closed): the **Model** override for the active cage. Clear it to
return to automatic detection. Overrides are saved in the `.blend` and change the
display grouping only.

**⋯ menu**: **Check All** and **Uncheck All** change inclusion flags for editable
Cloth objects in the current view layer. They preserve Blender's object selection
and leave excluded or linked objects alone.

**Cache to Bake** promotes frames already simulated into a bake. It does not run a
new simulation or fill missing frames; a partially played timeline produces a
partial bake. Empty, outdated, and unverified caches are skipped, and existing
bakes are left alone. Play the simulation again before promoting an outdated cache.

**Reset Bakes** confirms before freeing the checked objects' cloth bakes and
invalidating their existing simulation data. At the simulation start frame,
Blender immediately clears that data; a cleared cache is a successful reset
even when its status no longer says outdated. Simulate again to rebuild it.
Blender may also mark other physics caches on the same objects outdated, so
check any additional simulations before continuing. Other objects are left
alone. Reset is not a recoverable cache backup or a promise of ordinary Undo:
disk cache files may remain until subsequent simulation regenerates them.

Tick **Don't show again** in the reset confirmation to skip future reset warnings.
Restore the warning with **Show Reset Warning** in the Cloth Cache Manager add-on
preferences, or the Helix Tools preferences when using the full suite. This
choice follows Blender's normal preference saving; if Auto-Save Preferences is
disabled, use **Save Preferences** to keep it across restarts.

Batch actions preserve scene selection, active object, frame/subframe, visibility,
and simulation settings. Linked/read-only targets, external caches, and objects
excluded from the current view layer are skipped. Reset also skips globally
disabled objects that Blender cannot evaluate without changing visibility.
A batch action gives one summary report of processed, unchanged, skipped, and
failed cache counts, with the reasons; a failure on one target does not stop the
others.

Disable the older `cloth_cage_manager.py` copy before installing this extension.
The **Cloth Cache Manager** title, original operator IDs, and
`cloth_tool_selected` checkboxes are retained; the
panel moves from **Cloth Tools** into the shared **Helix Tools** tab.

## Texture Resolution

Use **Helix Tools → Texture Resolution** to make smaller alternatives for large
scene textures while retaining their originals. The header has a **⋯** menu and
`?`. The default minimum size is 4000 px. An image qualifies when either
dimension reaches that value: 4096×2048 qualifies just as 4096×4096 does. Half
resolution divides both dimensions by two (rounded down, with a minimum of one
pixel), so 4096×4096 becomes 2048×2048 and 8192×8192 becomes 4096×4096. Aspect
ratio is retained apart from rounding odd pixel dimensions.

**Main area**

- **Textures ≥** sets the threshold.
- **Create Half-Size Copies** (renamed in 1.2.0) locates eligible images
  referenced by the current scene, writes independent smaller image files,
  records each original/alternative pair, and switches its references to the
  alternatives. Run it again to include newly added eligible images; existing
  pairs are reused; edited source pixels regenerate their alternative.
- After the first run, **Original / Half Resolution** switches all tracked scene
  references together. Original files and original image pixels are not resized
  or overwritten.
- The status line shows the last result (images, skipped and failed counts, with a
  details button). While running it reads "Preparing textures… (Esc to stop)",
  then "Preparing 3 of 14: <name> (Esc to stop)"; **Esc** stops after completed
  images and keeps their alternatives. When tracked references use a mix of
  original and half-resolution images (for example after **Esc**), it reads
  "Mixed resolutions in use"; choose **Original** or **Half Resolution** to make
  them match.
- A warning appears when the file is unsaved and no output folder is set: copies
  would go to Blender's user folder.

**Options** (closed): **Output Folder** and **Include Shared Resources**.
By default, alternatives go into `helix_texture_variants/` beside the saved
project, or Blender's user data directory when the project is unsaved.

**Textures (N)** (closed): a one-line estimate at the top, such as "14 textures ·
est. VRAM 3.1 GB → 0.8 GB" (in MB when below 1 GB), then the tracked list with
each image's actual size pair.

**⋯ menu**: **Refresh Statistics** and **Texture Details**.

The scan includes material and world nodes, nested node groups, geometry-node
image inputs, legacy image textures, image empties, camera backgrounds, and
compositing images. It includes hidden objects and resources used by collection
instances. It does not process unrelated images merely stored in the `.blend`.
Shared references that also affect another scene are skipped by default;
**Include Shared Resources** opts into changing those references in every scene
that uses them. Linked/read-only references are skipped. The tool handles still
images only: UDIMs, movies, image sequences, multiview images, render results,
and missing image pixels are skipped.

Tracking and settings are saved in the `.blend` and survive switching between
standalone and suite installs. Save or pack generated or unsaved painted originals
before closing Blender, just as with other Blender image edits. Keep the generated
image files with the project; the tracked alternatives are external assets.
The tool does not delete old generated files. If you paint a smaller copy and
later refresh its pair, that edited image is retained with a fake user; save or
pack those image edits separately. Replacing a tracked reference with
an unrelated image is respected by subsequent switches.

The VRAM figures are estimates for the tracked image pixels, not live
measurements, and they exclude other resources. The panel reads a saved snapshot
so keeping it open does not scan the scene during viewport navigation or
playback. Setup, resolution switches, and canceled setup update the snapshot
automatically. After manually replacing textures or changing scene references,
use **⋯ → Refresh Statistics** to update the figures and resolution status. Files
saved with an older version may need one refresh to populate their first snapshot.

The estimates use uncompressed RGBA8, RGBA16F, or RGBA32F data with a complete
mip chain. Half width and half height use approximately one quarter of the pixel
storage, a roughly 75% reduction. Actual memory depends on GPU texture formats,
mipmaps, Blender's image cache, and which images are loaded. Retaining originals
allows instant restoration, but Blender may keep both image buffers in RAM;
switching resolution does not promise an immediate drop in the operating system's
reported memory use.
Downscaled images use PNG for byte images and full-precision OpenEXR for
floating-point images; file compression size is not a measurement of texture
memory.
