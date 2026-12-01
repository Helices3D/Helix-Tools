# Helix Tools UI Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give all seven Helix Tools one consistent, uncluttered sidebar layout: main action one click away, rare actions in a `⋯` menu, help in tooltips and docs. Every existing capability, operator ID and saved setting is kept.

**Architecture:**
- A shared layout helper (`ui.py`) and a scene cache (`scene_cache.py`) live in `shared/helix_updates/`. `scripts/sync_updaters.py` mirrors them into every package's `_updates/`.
- Each tool panel is rebuilt to the "tool anatomy" in the design: a header with `[quick] [⋯] [?]`, a main area that doesn't fold, and at most two folded sections.
- The test layout tracer learns header presets and menus, so the existing "every capability reachable" test keeps guarding the redesign.

**Tech Stack:** Blender 5.2.2 Python API (bpy), unittest via `tests/run_tests.py`, `bpy==5.2.2` wheel on Python 3.13.

**Spec:** `docs/superpowers/specs/2026-11-30-helix-tools-ui-cleanup-design.md` (target layouts, rules R1–R8, calls made). Audit with line references: `docs/superpowers/specs/2026-11-30-helix-tools-ui-audit.md`.

## Global Constraints

- **Supported Blender:** 5.2.2 to 5.2.3. Manifests keep `blender_version_min = "5.2.2"` and `blender_version_max = "5.2.3"`.
- **Nothing is renamed or removed:**
  - No operator `bl_idname` changes.
  - No registered property is renamed or unregistered. Properties dropped from the UI stay registered, but the code must ignore their saved values where the spec says so.
- **Each add-on still installs on its own.** Shared code reaches packages only through `python scripts/sync_updaters.py`. Never hand-edit an `_updates/` copy.
- **Section IDs** keep the form `helix_tools.<package>.<id>`. A section that survives keeps its current `section_id`, so its saved open/closed state carries over.
- **R5, button text:** a button's visible text equals its operator's `bl_label`. The only exceptions are listed in `TOGGLE_TEXT_ALLOWLIST` (Task 2).
- **R7, no scene scans in draw:** draw callbacks must not iterate `scene.objects`, `bpy.data.objects` or collection trees. They read `scene_cache.get(...)` instead. A `UIList.filter_items` over `scene.objects` is the one exception.
- **R6, safety:** destructive or file-writing operators confirm through `context.window_manager.invoke_confirm(self, event, title=..., confirm_text=...)`, and never sit in the header quick slot.
- **Docs URL base:** `https://github.com/Helices3D/Helix-Tools/blob/main/`.
- **Test environment** (set up once, in Task 1):
  ```bash
  uv venv --python 3.13 .venv
  uv pip install --python .venv/bin/python --only-binary=:all: -r requirements-test.txt
  export BLENDER_USER_RESOURCES="$PWD/.blender-test-user"
  export BLENDER_USER_CONFIG="$BLENDER_USER_RESOURCES/config" BLENDER_USER_SCRIPTS="$BLENDER_USER_RESOURCES/scripts" BLENDER_USER_DATAFILES="$BLENDER_USER_RESOURCES/datafiles" BLENDER_USER_EXTENSIONS="$BLENDER_USER_RESOURCES/extensions"
  mkdir -p "$BLENDER_USER_CONFIG" "$BLENDER_USER_SCRIPTS" "$BLENDER_USER_DATAFILES" "$BLENDER_USER_EXTENSIONS"
  ```
  Below, **`T <file>`** means `.venv/bin/python tests/run_tests.py --pattern <file>`, and **`T`** alone means the full suite (`--pattern 'test_*.py'`). Both `.venv/` and `.blender-test-user/` are already gitignored.

## Review Focus

These are the failure modes most likely to bite a real user that the task tests don't fully pin down. Each gets a test in its owning task.

1. **Legacy files with hidden settings saved.** Old `.blend` files may have Camera `scope='PREVIEW'`, Light `shadow_scope='ALL'`, Smart Empty `list_scope='ALL'` or `use_local_orientation=True`. Behavior must follow the new rules, not these invisible values. Tests: Tasks 5, 6 and 7.
2. **Jump-on-edit firing from scripts or file load.** Setting a time property from Python, a driver or file load must not move the playhead. Only an edit made in a 3D Viewport UI should. Test: Task 4.
3. **Enabling and disabling tools in any order**, including an auto-update reinstall. This must leave exactly one scene-cache handler set while any tool is enabled, and none after the last is disabled. Test: Task 3.
4. **Narrow sidebars (about 200 px).** The header's `[⋯] [?]` and the long titles ("Camera Timeline Culler") must not clip buttons away. The headless tracer can't see this. It's the manual native check in Task 11.
5. **A stale cached count after undo, redo, file load or object deletion.** Counts must refresh on the next redraw. Test: Task 3.

---

## Task 1: Shared layout helper, tracer support for headers and menus, test environment

**Files:**
- Create: `shared/helix_updates/ui.py`
- Generate (sync script): `addons/*/_updates/ui.py`, `suite/helix_tools/_updates/ui.py`
- Delete: `addons/{area_light_shadow_control,camera_timeline_culler,cloth_cache_manager,hair_contact_culler,jump_by_time,smart_empty}/_ui.py`, `addons/texture_resolution/_layout.py`
- Modify: the `from ._ui import …` / `from ._layout import …` lines in every add-on module, including the Texture submodules and Hair's uses of `HelixPanel`, `panel_header` and `wrapped_label`
- Modify: `tests/test_sidebar.py` (`Layout`, `SidebarDrawTests.draw`, `assert_closed_draws`)
- Test: `tests/test_tool_sidebar.py`, `tests/test_sidebar.py`

**Interfaces (Produces, in `<package>._updates.ui`):**
- `DOCS_BASE = "https://github.com/Helices3D/Helix-Tools/blob/main/"`
- `setup_layout(layout) -> UILayout`: same behavior as today.
- `section(layout, title, icon="NONE", *, package: str, section_id: str, default_closed: bool = False) -> UILayout | None`
  - Same as today, but the package is explicit. Callers pass `_PACKAGE = __package__.rsplit(".", 1)[-1]`.
  - The ID is `f"helix_tools.{package}.{section_id}"`.
- `primary(layout, operator: str, *, text: str | None = None, icon: str = "NONE", enabled: bool = True) -> OperatorProperties`: a full-width button with `scale_y = 1.25`.
- `status(layout, text: str, *, icon: str = "NONE", details: str | None = None) -> None`: one row with the label, plus an icon-only `INFO` button for operator `details` when it's given.
- `tool_header(layout, *, docs: str, menu: str | None = None, quick: tuple[str, str] | None = None) -> None`. Draws, in order:
  - `quick` as `(operator_id, icon)`, icon-only;
  - `layout.menu(menu, text="", icon='DOWNARROW_HLT')`;
  - `layout.operator("wm.url_open", text="", icon='HELP').url = DOCS_BASE + docs`.
- `wrapped_label(layout, text, context, icon="NONE", width=None) -> None`: moved unchanged from Hair's `_ui.py`.
- **Tracer** (`tests/test_sidebar.py`):
  - `Layout.menu(menu, **kw)` and `Layout.popover(*, panel, **kw)` draw the target `Menu` or `Panel` class into `trace.extras[f"menu:{id}"]` / `trace.extras[f"popover:{id}"]`.
  - `SidebarDrawTests.draw()` also runs `panel.draw_header_preset` (when the class defines it) into `trace.extras["header"]`.
  - Every operator control records `"text": kwargs.get("text")`.
  - Extras are never part of `trace.calls`.

- [ ] **Step 1: Set up the test environment and record a green baseline.** Run the environment commands from Global Constraints, then `T`. Expected: every test passes. If anything fails, stop and report it before changing code.
- [ ] **Step 2: Write the failing tests**

```python
# tests/test_tool_sidebar.py
class SharedLayoutHelperTests(unittest.TestCase):
    def test_every_package_uses_the_mirrored_layout_helper(self):
        canonical = (ROOT / "shared/helix_updates/ui.py").read_bytes()
        for name in MODULE_NAMES:
            with self.subTest(package=name):
                self.assertFalse((ROOT / "addons" / name / "_ui.py").exists())
                self.assertEqual((ROOT / "addons" / name / "_updates/ui.py").read_bytes(), canonical)
        self.assertFalse((ROOT / "addons/texture_resolution/_layout.py").exists())

    def test_section_ids_use_the_explicit_package(self):
        ui = importlib.import_module("smart_empty._updates.ui")
        trace = test_sidebar.LayoutTrace()
        ui.section(trace.layout, "Options", package="smart_empty", section_id="options")
        self.assertEqual(trace.panels, [("helix_tools.smart_empty.options", False)])

# tests/test_sidebar.py
def test_tracer_counts_header_and_menu_controls(self):
    # A throwaway Panel subclass whose draw_header_preset calls
    # ui.tool_header(layout, docs="README.md", menu=<throwaway Menu with one operator>)
    # must report both the menu's operator and "wm.url_open" in trace.controls,
    # and trace.calls must stay empty in mode="closed".
```

  (`ROOT = Path(__file__).resolve().parents[1]`.) Register the throwaway classes in the test's `setUp` and unregister them in cleanup.
- [ ] **Step 3: Run the tests and confirm they fail.** Run `T test_tool_sidebar.py`. Expected: FAIL, because `_ui.py` still exists and `ui.py` is missing.
- [ ] **Step 4: Implement.**
  - Create `shared/helix_updates/ui.py` with the interface above and run `python scripts/sync_updaters.py`.
  - In every add-on, define `_PACKAGE` and switch to `from ._updates.ui import …`, passing `package=_PACKAGE` to every `section()` call.
  - Delete the 7 local helper files.
  - Hair's `HelixPanel` and `panel_header` aren't shared helpers: move them into `hair_contact_culler/__init__.py`.
  - Extend the tracer as described. In `assert_closed_draws`, compare only `trace.calls`, never `trace.extras`.
- [ ] **Step 5: Run everything.** Run `T` and `python scripts/sync_updaters.py --check`. Expected: all pass, and the drawn UI is unchanged.
- [ ] **Step 6: Commit**

```bash
git add shared/helix_updates/ui.py addons suite tests
git commit -m "Share one layout helper and trace header menus in UI tests"
```

---

## Task 2: Root panel opens by default, docs button, button text matches operator names

**Files:**
- Modify: `shared/helix_updates/sidebar.py` (then sync)
- Modify: operator `bl_label`s and button `text=`, as listed below
- Test: `tests/test_tool_sidebar.py`, `tests/test_sidebar.py`

**Interfaces:**
- Consumes: `ui.tool_header` (Task 1).
- Produces:
  - `TOGGLE_TEXT_ALLOWLIST` in `tests/test_sidebar.py`;
  - the root panel without `DEFAULT_CLOSED`;
  - the final operator labels below, which later tasks must keep.

| Operator | New `bl_label` = button text |
|---|---|
| `alsc.capture_sizes` | Set Baseline |
| `alsc.restore_sizes` | Restore Sizes |
| `alsc.refresh_sizes` | Refresh Targets |
| `alsc.apply_shadows` | Apply Shadow Detail |
| `alsc.eevee_scene_quality` | Apply Render Preset |
| `alsc.restore_render_settings` | Restore Render Settings |
| `alsc.save_suggested_startup` | Save Startup File |
| `alsc.restore_previous_startup` | Restore Startup File |
| `alsc.status_details` | Operation Details (the button no longer shows a skipped count) |
| `object.camera_cull_restore` | Restore Collections |
| `cloth_manager.bake_from_cache` | Cache to Bake |
| `jbt.align_offset` | Align to Current Frame |
| `helix_textures.setup` | Create Half-Size Copies |

`TOGGLE_TEXT_ALLOWLIST` holds these (operator, text) pairs:
- `alsc.enable_eevee_shadows`: "Use Eevee & Enable Shadows"
- `object.camera_cull_toggle`: "Show Full Scene", "Show Culled Scene"
- `cloth_manager.set_included`: "Check All", "Uncheck All"
- `helix.hair_cull_build`: "Build Hair Trim", "Rebuild Hair Trim"
- `helix_textures.switch_resolution`: "Original", "Half Resolution"
- `object.smart_empty_rig_visibility`: "Hide", "Restore"

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_tool_sidebar.py
def test_root_panel_starts_open_and_links_docs(self):
    self.enable("jump_by_time")
    root = _registered_panel(self.helper.ROOT_PANEL_ID)
    self.assertNotIn("DEFAULT_CLOSED", root.bl_options)
    layout = _Layout()
    root.draw_header_preset(SimpleNamespace(layout=layout), bpy.context)
    self.assertEqual(layout.popovers[0]["panel"], self.helper.SELECTOR_PANEL_ID)
    self.assertIn("wm.url_open", [identifier for identifier, _ in layout.operators])

# tests/test_sidebar.py
def test_button_text_matches_operator_label(self):
    self.populated_scene()
    for package in MODULE_NAMES:
        for panel in self.panels[package]:
            for control in self.draw(panel).controls:
                text = control.get("text")
                if control["kind"] != "operator" or not text:
                    continue
                with self.subTest(package=package, operator=control["identifier"], text=text):
                    label = _operator_class(control["identifier"]).bl_label
                    self.assertTrue(text == label or (control["identifier"], text) in TOGGLE_TEXT_ALLOWLIST)
```

  `_operator_class(identifier)` resolves the class via `bpy.types.Operator.bl_rna_get_subclass_py(f"{NS.upper()}_OT_{name}")`. `_Layout.operator` in `test_tool_sidebar.py` must return an object that accepts `.url`.
- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_tool_sidebar.py` and `T test_sidebar.py`. Expected: FAIL. The root panel still has `DEFAULT_CLOSED`, and the label mismatches are listed.
- [ ] **Step 3: Implement.**
  - In `sidebar.py`, remove `bl_options = {'DEFAULT_CLOSED'}` from `HELIX_TOOLS_PT_main`.
  - Make `draw_header_preset` draw the filter popover, then `ui.tool_header(self.layout, docs="README.md")`. Import `ui` relatively, since it's the same `_updates` package.
  - Apply the label table. Where a button passed different `text=`, drop the `text=` or set it to the new label.
  - Run `python scripts/sync_updaters.py`.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add shared addons suite tests
git commit -m "Open the Helix Tools root by default and match button text to operator names"
```

---

## Task 3: Scene cache for draw-time counts

**Files:**
- Create: `shared/helix_updates/scene_cache.py` (then sync)
- Modify: `shared/helix_updates/sidebar.py`. `acquire()` installs the handlers when the first owner arrives; `release()` uninstalls them when the last owner leaves.
- Test: `tests/test_scene_cache.py` (new)

**Interfaces (Produces, in `<package>._updates.scene_cache`):**
- `get(scene: bpy.types.Scene, key: str, compute: Callable[[], T]) -> T`
  - Returns the value cached for `(scene.as_pointer(), key)`. Calls `compute()` only when nothing is cached or after `invalidate()`.
  - Callers cache plain values (ints, strs, tuples of names). Never cache RNA references.
- `invalidate(*_args) -> None`: clears everything. It's the handler body.
- `install() -> None` and `uninstall() -> None`. These are idempotent. They add or remove `invalidate` on `bpy.app.handlers.depsgraph_update_post`, `load_post`, `undo_post` and `redo_post`.
- State lives in `sys.modules["_helix_tools_scene_cache_v1"]` (the same pattern as `sidebar.runtime()`), so all packages share one cache and one handler set.

- [ ] **Step 1: Write the failing tests**

```python
class SceneCacheTests(unittest.TestCase):
    def test_computes_once_until_invalidated(self):
        calls = []
        compute = lambda: calls.append(1) or len(calls)
        self.assertEqual(cache.get(bpy.context.scene, "k", compute), 1)
        self.assertEqual(cache.get(bpy.context.scene, "k", compute), 1)
        cache.invalidate()
        self.assertEqual(cache.get(bpy.context.scene, "k", compute), 2)

    def test_keys_are_per_scene(self):
        other = bpy.data.scenes.new("Cache Other")
        self.addCleanup(bpy.data.scenes.remove, other)
        self.assertEqual(cache.get(bpy.context.scene, "k", lambda: "a"), "a")
        self.assertEqual(cache.get(other, "k", lambda: "b"), "b")

    def test_object_deletion_refreshes_on_next_get(self):
        scene = bpy.context.scene
        count = lambda: len(scene.objects)
        before = cache.get(scene, "n", count)
        obj = bpy.data.objects.new("Cache Temp", None)
        scene.collection.objects.link(obj)
        bpy.context.view_layer.update()  # fires depsgraph_update_post
        self.assertEqual(cache.get(scene, "n", count), before + 1)

    def test_handlers_follow_first_and_last_sidebar_owner(self):
        # acquire("jump_by_time") then acquire("smart_empty"):
        #   invalidate appears exactly once in each of the 4 handler lists.
        # Release one owner: still exactly once.
        # Release the last owner: zero times.
        # Repeat acquire/release twice to cover update-reinstall cycles.
```

- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_scene_cache.py`. Expected: FAIL with `ModuleNotFoundError: … scene_cache`.
- [ ] **Step 3: Implement** `scene_cache.py`, and call `scene_cache.install()` / `uninstall()` from `sidebar.acquire()` / `release()`. Then run `python scripts/sync_updaters.py`.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T test_scene_cache.py` and `T test_tool_sidebar.py`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add shared addons suite tests/test_scene_cache.py
git commit -m "Add a shared scene cache so sidebar redraws stop scanning scenes"
```

---

> **Tasks 4–10 don't depend on each other.** All of them edit `BASELINE_CONTROLS` and the per-tool expectations in `tests/test_sidebar.py`, so run them one after another on one branch. If they run in parallel, merge that file by hand.
>
> **Each tool task uses this draw-test pattern:** `self.draw(panel, mode="defaults")` for what users see first, and `self.draw(panel)` for everything open. "Main area" means `control["section"] is None`. Headers come from `trace.headers`.
>
> **Each tool task's "Header:" line** means adding `def draw_header_preset(self, context): ui.tool_header(self.layout, docs=…, menu=…)` to the tool's panel class.
>
> **Main-area rule (R2):** one status line, plus at most one warning line when something needs attention.

## Task 4: Jump By Time

**Files:**
- Modify: `addons/jump_by_time/__init__.py`
  - props at `:118-164`;
  - `JBT_OT_jump` at `:206-240`;
  - `JBT_PT_panel` at `:264-332`.
- Test: `tests/test_timeline.py`, `tests/test_sidebar.py`

**Interfaces:**
- Consumes: `ui.primary`, `ui.status`, `ui.tool_header`, `ui.section` (Task 1).
- Produces:
  - `status_line(scene) -> tuple[str, str]`: returns `(text, icon)`.
  - `_jump_on_edit(scene, context) -> None`: the update callback.

- [ ] **Step 1: Write the failing tests**

```python
def test_panel_has_only_an_options_section(self):            # test_sidebar.py
    trace = self.draw(self.panels["jump_by_time"][0], mode="defaults")
    self.assertEqual(trace.panels, [("helix_tools.jump_by_time.timeline_mapping", True)])
    self.assertEqual(trace.headers[0][1], "Options")

def test_align_sits_in_main_area(self):
    controls = self.draw(self.panels["jump_by_time"][0], mode="defaults").controls
    self.assertIn(("jbt.align_offset", None), [(c["identifier"], c["section"]) for c in controls])

def test_status_reports_the_specific_frame_rate_error(self):  # test_timeline.py
    with mock.patch.object(jbt, "selected_fps", side_effect=ValueError("Frame rate must be above 0")):
        self.assertEqual(jbt.status_line(self.scene), ("Frame rate must be above 0", "ERROR"))

def test_status_shows_target_and_clamping(self):
    # offset 100, 2 s + 5 frames at 30 fps -> ("→ Frame 165", "NONE")
    # range_policy CLAMP with frame_end 150 -> ("→ Frame 150 (clamped from 165)", "NONE")

def test_editing_time_in_the_viewport_jumps(self):
    self.scene.jbt_offset, self.scene.jbt_seconds = 100, 2
    jbt._jump_on_edit(self.scene, SimpleNamespace(area=SimpleNamespace(type="VIEW_3D")))
    self.assertEqual(self.scene.frame_current, 100 + 2 * round(jbt.effective_fps(self.scene)))

def test_setting_time_from_a_script_does_not_jump(self):
    self.scene.frame_current = 1
    self.scene.jbt_seconds = 3            # background context: no area
    self.assertEqual(self.scene.frame_current, 1)

def test_jump_adds_no_undo_step(self):
    self.assertNotIn("UNDO", jbt.JBT_OT_jump.bl_options)
```

- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_timeline.py` and `T test_sidebar.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Add `update=_jump_on_edit` to `jbt_seconds`, `jbt_frames` and `jbt_timestamp`. Don't add it to `jbt_offset`.
  - The callback jumps only when `getattr(context, "area", None)` has `type == 'VIEW_3D'`. It uses `target_frame` and `resolve_target` and swallows `ValueError`/`OverflowError`.
  - Drop `"UNDO"` from `JBT_OT_jump.bl_options`.
  - Redraw the panel to the spec layout:
    - Format is an expanded row.
    - Start Frame sits in a row with an icon-only `jbt.align_offset` (icon `'EYEDROPPER'`).
    - Then `ui.primary(layout, "jbt.jump_to_time")`, followed by `text, icon = status_line(scene)` and `ui.status(layout, text, icon=icon)`.
    - The `timeline_mapping` section is retitled "Options" and holds Scene Frame Rate, Frame Rate and Outside Range.
    - The Jump Preview section is deleted.
  - Header: `ui.tool_header(docs="docs/usage.md#jump-by-time")`.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T test_timeline.py` and `T test_sidebar.py`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add addons/jump_by_time tests
git commit -m "Jump By Time: one main area, jump on edit, specific errors"
```

---

## Task 5: Smart Empty

**Files:**
- Modify: `addons/smart_empty/__init__.py`
  - `_in_list_scope`;
  - the add operator at `:294-387`;
  - `SMART_EMPTY_UL_anchors` at `:499-539`;
  - the panel at `:542-612`;
  - `register()` and `unregister()`.
- Test: `tests/test_empties.py`, `tests/test_sidebar.py`

**Interfaces:**
- Consumes: `ui.*`, `scene_cache.get`.
- Produces:
  - `_draw_empty_add_menu(self, context) -> None`, appended to `bpy.types.VIEW3D_MT_empty_add`;
  - `_draw_pose_menu(self, context) -> None`, appended to `bpy.types.VIEW3D_MT_pose_context_menu`;
  - `anchor_label(count: int) -> str`.

- [ ] **Step 1: Write the failing tests**

```python
def test_add_never_changes_transform_orientation(self):
    self.scene.transform_orientation_slots[0].type = "GLOBAL"
    self.scene.helix_smart_empty_settings.use_local_orientation = True   # legacy value
    self.assertEqual(bpy.ops.object.add_smart_empty_baked(), {"FINISHED"})
    self.assertEqual(self.scene.transform_orientation_slots[0].type, "GLOBAL")

def test_list_scope_is_rig_when_chosen_else_all(self):
    # two rigs with one anchor each, plus one object anchor;
    # settings.list_scope = "RIG" (legacy value)
    # rig None -> 3 anchors in scope; rig = rig_a -> 1 anchor in scope

def test_anchor_label_pluralizes(self):
    self.assertEqual([smart_empty.anchor_label(n) for n in (0, 1, 2)],
                     ["No anchors", "1 anchor", "2 anchors"])

def test_native_menu_entries_follow_registration(self):
    self.assertIn(smart_empty._draw_empty_add_menu, bpy.types.VIEW3D_MT_empty_add.draw._draw_funcs)
    self.assertIn(smart_empty._draw_pose_menu, bpy.types.VIEW3D_MT_pose_context_menu.draw._draw_funcs)
    smart_empty.unregister()
    self.addCleanup(smart_empty.register)
    self.assertNotIn(smart_empty._draw_empty_add_menu,
                     getattr(bpy.types.VIEW3D_MT_empty_add.draw, "_draw_funcs", []))

def test_sections_are_options_and_anchors_closed(self):          # test_sidebar.py
    trace = self.draw(self.panels["smart_empty"][0], mode="defaults")
    self.assertEqual([default for _, default in trace.panels], [True, True])
    self.assertEqual(trace.headers[0][1], "Options")
    self.assertTrue(trace.headers[1][1].startswith("Anchors ("))
```

- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_empties.py` and `T test_sidebar.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Delete the `use_local_orientation` branch (`:365-366`).
  - `_in_list_scope` ignores `list_scope`: if `settings.rig` is set it uses that rig, otherwise any tracked anchor.
  - Count anchors with `scene_cache.get(scene, f"smart_empty.count:{rig_ptr}", …)`.
  - Redraw to the spec:
    - The main area holds the context label (which serves as its status line), Head/Tail and `ui.primary(layout, "object.add_smart_empty_baked")`.
    - `anchor_options` becomes "Options" (closed) and loses Local Axes.
    - `tracked_anchors` becomes "Anchors (N)" (closed) and loses the Show scope.
  - Append and remove both menu draw functions in `register()` and `unregister()`.
  - Header: `ui.tool_header(docs="docs/usage.md#smart-empty")`.
  - Remove `"use_local_orientation"` and `"list_scope"` from `BASELINE_CONTROLS["smart_empty"]`.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T test_empties.py` and `T test_sidebar.py`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add addons/smart_empty tests
git commit -m "Smart Empty: no orientation side effect, simpler anchor list, Add and Pose menu entries"
```

---

## Task 6: Camera Timeline Culler

**Files:**
- Modify: `addons/camera_timeline_culler/__init__.py`
  - `_range` near `:262`;
  - the scan at `:345-423`;
  - the toggle at `:504-519`;
  - the panel at `:560-629`.
- Test: `tests/test_culling.py`, `tests/test_sidebar.py`

**Interfaces:**
- Consumes: `ui.*`, `scene_cache.get`.
- Produces: `scan_blocker(scene) -> str | None`, the first reason a scan can't run, or `None`.

- [ ] **Step 1: Write the failing tests**

```python
def test_range_follows_the_scene_preview_toggle(self):
    s = self.scene
    s.frame_start, s.frame_end, s.frame_preview_start, s.frame_preview_end = 1, 100, 20, 40
    s.camera_cull_settings.scope = "PREVIEW"            # legacy value is ignored
    s.use_preview_range = False
    self.assertEqual(culler._range(s), (1, 100))
    s.use_preview_range = True
    self.assertEqual(culler._range(s), (20, 40))

def test_compare_toggle_keeps_renders_culled(self):
    group = self.scan_with_one_culled_object()
    bpy.ops.object.camera_cull_toggle()
    self.assertFalse(group.hide_viewport)
    self.assertTrue(group.hide_render)

def test_scan_blocker_reasons(self):
    # no scene.camera and first camera marker at frame 10, frame_start 1
    #   -> "No camera on frames 1–9"
    # a camera of type 'PANO' -> "Panoramic cameras can't be scanned"
    # scene.render.use_multiview True -> "Multiview isn't supported"
    # a valid camera -> None

def test_scan_poll_explains_the_blocker(self):
    self.scene.render.use_multiview = True
    self.assertFalse(bpy.ops.object.camera_cull_timeline.poll())

def test_only_options_section_remains(self):                      # test_sidebar.py
    self.camera_results()
    trace = self.draw(self.panels["camera_timeline_culler"][0], mode="defaults")
    self.assertEqual([h[1] for h in trace.headers], ["Options"])
```

- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_culling.py` and `T test_sidebar.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - `_range` reads `scene.use_preview_range` and never reads `settings.scope`.
  - The toggle flips only `hide_viewport`.
  - `scan_blocker` covers the three cases above, using only `scene.camera`, `scene.timeline_markers` and `scene.render.use_multiview`. The scan operator's poll calls it, with `cls.poll_message_set(reason)`.
  - Cache `_scene_group` and `_group_error` results by name via `scene_cache`.
  - Redraw:
    - The main area holds Camera with a cut count, "Frames s–e" (adding " · preview range" when it's on), the blocker (`ERROR` icon) when there is one, and `ui.primary("object.camera_cull_timeline")`.
    - When results exist, add a status of "N objects culled", the toggle and Restore Collections. Fold the last-scan summary into that status.
    - `sampling_options` becomes "Options".
    - Delete the `sampling`, `results` and `about` sections.
  - Header: `ui.tool_header(docs="docs/usage.md#camera-timeline-culler")`.
  - Remove `"scope"` from `BASELINE_CONTROLS["camera_timeline_culler"]`.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T test_culling.py` and `T test_sidebar.py`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add addons/camera_timeline_culler tests
git commit -m "Camera Culler: follow the preview range, keep renders culled, explain blocked scans"
```

---

## Task 7: Light Control

**Files:**
- Modify: `addons/area_light_shadow_control/__init__.py`
  - `_size_update` at `:245-304`;
  - `capture_sizes` at `:487`;
  - `apply_shadows` at `:672`;
  - the startup poll at `:1079-1088`;
  - the panels at `:1153-1300`;
  - the `CLASSES` list.
- Test: `tests/test_lighting.py`, `tests/test_sidebar.py`

**Interfaces:**
- Consumes: `ui.*`, `scene_cache.get`.
- Produces:
  - `ALSC_MT_more(bpy.types.Menu)` with `bl_idname = "ALSC_MT_more"`;
  - `startup_restore_available() -> bool`, which reads a cached module flag and is refreshed by `load_post` and both startup operators;
  - one panel class, `VIEW3D_PT_alsc_main`.

- [ ] **Step 1: Write the failing tests**

```python
def test_one_panel_two_closed_sections(self):                    # test_sidebar.py
    panels = self.panels["area_light_shadow_control"]
    self.assertEqual([p.__name__ for p in panels], ["VIEW3D_PT_alsc_main"])
    trace = self.draw(panels[0], mode="defaults")
    self.assertEqual([h[1] for h in trace.headers], ["Shadow Detail", "Render Preset"])
    self.assertTrue(all(default for _, default in trace.panels))

def test_maintenance_actions_live_in_the_more_menu(self):
    self.light()
    trace = self.draw(self.panels["area_light_shadow_control"][0])
    menu = {c["identifier"] for c in trace.controls if c["section"] == "menu:ALSC_MT_more"}
    self.assertEqual(menu, {"alsc.capture_sizes", "alsc.refresh_sizes", "minimum_size", "alsc.status_details"})

def test_set_baseline_waits_for_zero_reduction(self):            # test_lighting.py
    self.settings.size_reduction = 1.0
    self.assertFalse(bpy.ops.alsc.capture_sizes.poll())
    self.settings.size_reduction = 0.0
    self.assertTrue(bpy.ops.alsc.capture_sizes.poll())

def test_refresh_at_zero_neither_captures_nor_splits(self):
    a, b = self.two_lights_sharing_data(one_outside_scope=True)
    bpy.ops.alsc.refresh_sizes()
    self.assertIs(a.data, b.data)
    self.assertNotIn(BASELINE_KEY, a.data)

def test_shadow_detail_ignores_legacy_entire_scene_override(self):
    inside, outside = self.collection_scope_with_one_light_outside()
    self.settings.shadow_scope = "ALL"                             # legacy value
    self.settings.shadow_casting = "OFF"
    bpy.ops.alsc.apply_shadows()
    self.assertTrue(outside.data.use_shadow)

def test_restore_startup_poll_reads_no_files(self):
    with mock.patch("pathlib.Path.exists", side_effect=AssertionError("disk read in poll")):
        bpy.ops.alsc.restore_previous_startup.poll()
```

  (`BASELINE_KEY = "_area_light_shadow_control_baseline_v1"`.) Add `two_lights_sharing_data(one_outside_scope)` and `collection_scope_with_one_light_outside()` as fixture helpers on the lighting test class. Each builds the named situation with `settings.scope = "COLLECTIONS"`, and returns the two light objects.
- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_lighting.py` and `T test_sidebar.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Delete `VIEW3D_PT_alsc_sizes`, `VIEW3D_PT_alsc_shadows` and `VIEW3D_PT_alsc_scene`. Draw everything in `VIEW3D_PT_alsc_main`, in the spec order:
    - The main area holds Lights (expanded), the collection list when the scope is Collections, the light count from `scene_cache`, `ui.primary(layout, "alsc.enable_eevee_shadows")`, Size type (expanded), Reduction with its percentage, Restore Sizes, and `ui.status(layout, settings.last_status, details="alsc.status_details" if settings.last_skipped or settings.last_errors else None)`.
    - The Shadow Detail section reuses the existing shadow section ID.
    - The Render Preset section reuses the existing preset section ID. It holds Viewport Jitter, Apply Render Preset, Restore Render Settings, then a "Startup File" label row with Save Startup File and Restore Startup File.
  - `ALSC_MT_more` holds Set Baseline, Refresh Targets, `prop(settings, "minimum_size")` and Operation Details.
  - `capture_sizes.poll` returns False when `size_reduction != 0`, with `poll_message_set("Set Reduction to 0 first")`.
  - `_size_update` returns early when the reduction is 0 and no baseline exists, so it never captures or isolates data.
  - `apply_shadows` always uses `settings.scope`. The hidden `shadow_scope` is ignored, but the `every_scene_light` operator property stays for scripts.
  - Both startup operators get `invoke_confirm` with their current text condensed to one line. The restore poll uses `startup_restore_available()`.
  - Header: `ui.tool_header(docs="docs/usage.md#light-size-and-shadow-control", menu="ALSC_MT_more")`.
  - Remove `"shadow_scope"` from `BASELINE_CONTROLS["area_light_shadow_control"]`.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T test_lighting.py` and `T test_sidebar.py`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add addons/area_light_shadow_control tests
git commit -m "Light Control: one panel, safe baselines, maintenance in a menu"
```

---

## Task 8: Hair Contact Culler

**Files:**
- Modify: `addons/hair_contact_culler/__init__.py`
  - the readiness check at `:49-71`;
  - the build-time checks at `:131-150` and `:254-280`;
  - remove/validate at `:461-476`;
  - the panel at `:500-604`.
- Modify: `README.md`, `WORKFLOW.md`, `PROVENANCE.md` in that folder (version strings).
- Test: `tests/test_hair.py`, `tests/test_sidebar.py`

**Interfaces:**
- Consumes: `ui.*` (including `wrapped_label`).
- Produces:
  - `input_problem(source, garments) -> str | None`: the first failing input rule, as a user-facing sentence.
  - `HAIR_MT_more(bpy.types.Menu)` with `bl_idname = "HAIR_MT_more"`.

- [ ] **Step 1: Write the failing tests**

```python
INPUT_CASES = (
    ("catmull_rom", "Hair must use Poly curves (Edit Mode › Curves › Set Curve Type › Poly)"),
    ("no_radius",   "Hair needs a radius attribute"),
    ("two_materials", "Hair must use one material"),
    ("non_uniform_scale", "Apply the hair object's scale first"),
    ("shared_data", "Hair data is shared with another object"),
)
def test_build_is_disabled_with_the_first_input_problem(self):
    for case, message in INPUT_CASES:
        with self.subTest(case=case):
            source, garment = self.prepared_inputs(case)      # fixture helper in _hair_fixtures.py
            self.assertEqual(hair.input_problem(source, [garment]), message)
            self.assertFalse(bpy.ops.helix.hair_cull_build.poll())

def test_status_is_drawn_once_and_says_built(self):              # test_sidebar.py
    self.hair(built=True)
    trace = self.draw(self.panels["hair_contact_culler"][0])
    labels = [entry[1] for calls in trace.calls.values() for entry in calls if entry[0] == "label"]
    labels += [entry[1] for entry in trace.root_calls if entry[0] == "label"]
    self.assertEqual(labels.count("Trim built"), 1)

def test_remove_setup_asks_first(self):
    wm = SimpleNamespace(invoke_confirm=mock.Mock(return_value={"RUNNING_MODAL"}))
    op = hair.HAIR_OT_remove.__new__(hair.HAIR_OT_remove)
    self.assertEqual(hair.HAIR_OT_remove.invoke(op, SimpleNamespace(window_manager=wm), None), {"RUNNING_MODAL"})
    wm.invoke_confirm.assert_called_once()

def test_versions_agree(self):
    folder = ROOT / "addons/hair_contact_culler"
    self.assertEqual(hair.bl_info["version"], (0, 5, 0))
    for name in ("README.md", "WORKFLOW.md", "PROVENANCE.md"):
        self.assertNotIn("0.2.1", (folder / name).read_text())
```

  `HAIR_OT_remove` is a stand-in for whichever class has `bl_idname "helix.hair_cull_remove"`. Use its real name.
- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_hair.py` and `T test_sidebar.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Move the build-time raises into `input_problem` (the build still calls it, as a guard). The readiness check returns its message, so Build's poll is False with that message.
  - Replace "Version 0.2 supports…" texts with plain rules.
  - Status text: "Trim built" (✓) or the stale/error status, drawn once in the main area.
  - Redraw to the spec:
    - `garments` becomes "Garments (N)" (closed after setup).
    - A new "Options" section, reusing `advanced`'s ID, holds Strand Root, Extra Clearance and the root-detection summary.
    - Delete `maintenance` and both Quick Guide buttons.
  - `HAIR_MT_more` holds Check Saved Inputs and Remove Setup.
  - Give Remove Setup an `invoke_confirm` with `title="Remove Hair Trim Setup?"` and `confirm_text="Remove"`.
  - Add `"UNDO"` to the validate operator.
  - Header: `ui.tool_header(docs="addons/hair_contact_culler/WORKFLOW.md", menu="HAIR_MT_more")`.
  - Remove `"helix.hair_cull_help"` from `BASELINE_CONTROLS["hair_contact_culler"]`. The operator stays registered.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T test_hair.py` and `T test_sidebar.py`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add addons/hair_contact_culler tests
git commit -m "Hair Culler: check inputs before Build, show status once, confirm removal"
```

---

## Task 9: Cloth Cache Manager

**Files:**
- Modify: `addons/cloth_cache_manager/__init__.py`
  - reports at `:205-206`;
  - the panel at `:305-408`;
  - `CLASSES`.
- Modify: `addons/cloth_cache_manager/_groups.py`, only if `cloth_groups` needs a cache-friendly signature.
- Test: `tests/test_cloth.py`, `tests/test_sidebar.py`

**Interfaces:**
- Consumes: `ui.*`, `scene_cache.get`.
- Produces:
  - `summary(processed: int, unchanged: int, skipped: int, failed: int) -> str`;
  - `CLOTH_MT_more(bpy.types.Menu)` with `bl_idname = "CLOTH_MT_more"`.

- [ ] **Step 1: Write the failing tests**

```python
def test_each_cage_is_one_row_without_cache_detail_lines(self):   # test_sidebar.py
    for index in range(3):
        self.cloth_named(f"Cage {index}")
    trace = self.draw(self.panels["cloth_cache_manager"][0])
    labels = [e[1] for calls in trace.calls.values() for e in calls if e[0] == "label"]
    self.assertFalse([l for l in labels if l.startswith("Frames ") or l == "No cache data"])
    self.assertEqual(sum(1 for c in trace.controls if c["identifier"] == "cloth_tool_selected"), 3)

def test_sections_are_groups_plus_options(self):
    self.cloth()
    titles = [h[1] for h in self.draw(self.panels["cloth_cache_manager"][0]).headers]
    self.assertNotIn("Cloth Objects", titles)
    self.assertNotIn("Grouping", titles)
    self.assertNotIn("About", titles)
    self.assertEqual(titles[-1], "Options")

def test_model_override_is_shown_for_the_active_cage_only(self):
    cages = [self.cloth_named(f"Cage {i}") for i in range(3)]
    bpy.context.view_layer.objects.active = cages[1]
    controls = self.draw(self.panels["cloth_cache_manager"][0]).controls
    self.assertEqual([c["data"] for c in controls if c["identifier"] == "cloth_tool_model"], [cages[1]])

def test_batch_actions_report_one_summary(self):                  # test_cloth.py
    self.assertEqual(cloth.summary(2, 1, 3, 0), "Baked 2 · 1 unchanged · 3 skipped")
    # Run bake_from_cache with 3 skippable caches and mock.patch the operator's report:
    # exactly one report call, level {"WARNING"}.
```

  Add a `cloth_named(name)` helper beside `cloth()` in `SidebarDrawTests`.
- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_cloth.py` and `T test_sidebar.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - The main area holds the count line ("N of M cages · B baked · O outdated", computed through `scene_cache`), `ui.primary("cloth_manager.bake_from_cache")`, Reset Bakes, and a hint when nothing is included.
  - Group sections keep their IDs. Each row is one line: checkbox with name, a status icon with text ("Baked" / "Unbaked", plus " · outdated"), then `show_viewport` and `show_render` as icons. Cages with several Cloth modifiers get one indented line per modifier.
  - The new "Options" section (ID `options`, closed) holds `cloth_tool_model` for the active object, or "Select a cloth cage" when the active object isn't one.
  - Delete `cloth_objects`, `grouping` and `about`. `CLOTH_MT_more` holds Check All and Uncheck All.
  - Report once per batch action with `summary(...)`. Append up to three `"<object>: <reason>"` items, then `"+N more"`, using the reason strings the action already produces. Use the `WARNING` level when anything was skipped or failed, `INFO` otherwise.
  - Header: `ui.tool_header(docs="docs/usage.md#cloth-cache-manager", menu="CLOTH_MT_more")`.
  - Add `"cloth_tool_model"` to fields and `"cloth_manager.set_included"` to operators in `BASELINE_CONTROLS["cloth_cache_manager"]`.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T test_cloth.py` and `T test_sidebar.py`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add addons/cloth_cache_manager tests
git commit -m "Cloth Cache Manager: one line per cage, one summary report"
```

---

## Task 10: Texture Resolution

**Files:**
- Modify: `addons/texture_resolution/__init__.py`
  - the setup operator at `:109-193`;
  - the panel at `:324-419`.
- Modify: `addons/texture_resolution/_core.py:183`, where the progress label is computed.
- Test: `tests/test_textures.py`, `tests/test_sidebar.py`

**Interfaces:**
- Consumes: `ui.*`.
- Produces:
  - `progress_text(scene) -> str | None`, read from a module dict `_PROGRESS: dict[int, tuple[int, int, str]]` keyed by `scene.as_pointer()` and written by the modal step;
  - `memory_line(snapshot: dict) -> str`;
  - `HELIX_TEXTURES_MT_more(bpy.types.Menu)`.

- [ ] **Step 1: Write the failing tests**

```python
def test_unsaved_file_warning(self):                              # test_sidebar.py
    self.assertEqual(bpy.data.filepath, "")
    labels = self.main_labels("texture_resolution")
    self.assertIn("Unsaved file: copies will go to Blender's user folder", labels)
    self.scene.helix_texture_resolution.output_directory = tempfile.gettempdir()
    self.assertNotIn("Unsaved file: copies will go to Blender's user folder", self.main_labels("texture_resolution"))

def test_memory_is_one_line_in_the_textures_section_and_help_sections_are_gone(self):
    self.populated_scene()
    trace = self.draw(self.panels["texture_resolution"][0])
    self.assertEqual([h[1] for h in trace.headers], ["Options", "Textures (1)"])
    textures_id = trace.panels[1][0]
    vram = [e for e in trace.calls[textures_id] if e[0] == "label" and "VRAM" in e[1]]
    self.assertEqual(len(vram), 1)
    self.assertFalse([t for t in self.main_labels("texture_resolution") if "VRAM" in t])

def test_progress_shows_count_and_name(self):                    # test_textures.py
    tr._PROGRESS[self.scene.as_pointer()] = (3, 14, "wood_albedo")
    self.addCleanup(tr._PROGRESS.clear)
    self.assertEqual(tr.progress_text(self.scene), "Preparing 3 of 14: wood_albedo (Esc to stop)")

def test_memory_line(self):
    snapshot = {"available": True, "vram_original": 3.1 * 2**30, "vram_half": 0.8 * 2**30, "count": 14}
    self.assertEqual(tr.memory_line(snapshot), "14 textures · est. VRAM 3.1 GB → 0.8 GB")

def test_report_line_keeps_skip_and_fail_counts(self):
    self.scene.helix_texture_resolution.last_report = "Setup: 3 images; 1 skipped; 0 failed"
    self.assertIn("Setup: 3 images · 1 skipped · 0 failed", self.main_labels("texture_resolution"))
```

  `main_labels(package)` is a new `SidebarDrawTests` helper returning the label texts in `trace.root_calls`. Match the snapshot's real key names when writing `memory_line`; the dict keys above are placeholders.
- [ ] **Step 2: Run the tests and confirm they fail.** Run `T test_textures.py` and `T test_sidebar.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - The main area holds:
    - Min Size (label "Textures ≥");
    - `ui.primary(layout, "helix_textures.setup")`;
    - the Original / Half Resolution row, once records exist;
    - the status line: `progress_text(scene)` while running, otherwise `ui.status(layout, last_report.replace(";", " ·"), details="helix_textures.details")`;
    - the unsaved warning, shown when `bpy.data.filepath == ""` and `output_directory == ""`.
  - Sections: `settings` becomes "Options" (closed). `sizes` becomes "Textures (N)" (closed) and starts with the `memory_line(snapshot)` label.
  - Delete `resolution` (its content moves to the main area), `memory` and `about`.
  - `HELIX_TEXTURES_MT_more` holds Refresh Statistics and Details. The memory caveats go into Refresh Statistics' `bl_description`.
  - The modal step writes `_PROGRESS`, and clears it on finish or cancel.
  - Header: `ui.tool_header(docs="docs/usage.md#texture-resolution", menu="HELIX_TEXTURES_MT_more")`.
- [ ] **Step 4: Run the tests and confirm they pass.** Run `T test_textures.py` and `T test_sidebar.py`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add addons/texture_resolution tests
git commit -m "Texture Resolution: clearer main action, one-line memory, unsaved-file warning"
```

---

## Task 11: Docs, versions, release checks, native visual check

**Files:**
- Modify: `README.md`, `docs/usage.md`, `docs/development.md`, `addons/*/README.md` where they describe controls.
- Modify: every `blender_manifest.toml` and matching `bl_info["version"]`:
  - suite 1.5.0 → **1.6.0**;
  - jump_by_time, smart_empty, camera_timeline_culler 2.3.0 → **2.4.0**;
  - area_light_shadow_control 1.5.0 → **1.6.0**;
  - hair_contact_culler 0.5.0 → **0.6.0**;
  - cloth_cache_manager 1.6.0 → **1.7.0**;
  - texture_resolution 1.1.0 → **1.2.0**.
- Test: `tests/test_bundle.py` (versions agree), plus the release scripts.

- [ ] **Step 1: Write the failing test**

```python
def test_manifest_and_bl_info_versions_agree(self):
    for name in MODULE_NAMES:
        with self.subTest(package=name):
            manifest = tomllib.loads((ROOT / "addons" / name / "blender_manifest.toml").read_text())
            module = importlib.import_module(name)
            self.assertEqual(manifest["version"], ".".join(map(str, module.bl_info["version"])))
            self.assertEqual(manifest["version"], EXPECTED_VERSIONS[name])
```

  `EXPECTED_VERSIONS` holds the values listed above. Add the suite equivalent too.
- [ ] **Step 2: Run the test and confirm it fails.** Run `T test_bundle.py`. Expected: FAIL on version mismatch.
- [ ] **Step 3: Update docs and versions.**
  - `docs/usage.md`: per tool, describe the main area, Options, the `⋯` menu and the `?` link. Remove every mention of About, Quick Guide, Jump Preview, Sampling Options, Grouping, Memory, Range, Targets and Local Axes. Note the behavior changes:
    - jump on edit;
    - compare is viewport-only;
    - Set Baseline needs Reduction 0;
    - shadow detail uses the Lights scope.
  - `docs/development.md`: replace the "Keep sidebar controls consistent with Light Control" paragraph with rules R1–R8 from the spec, and document `ui.py` and `scene_cache.py`.
  - README sidebar paragraph: the root panel now starts open.
  - Bump the versions.
- [ ] **Step 4: Run the full checks.**
  - `T`, `python scripts/sync_updaters.py --check`, `python scripts/build_releases.py`, `python scripts/validate_releases.py`, `python scripts/check_release_install.py`.
  - Expected: all pass and `dist/` holds 8 ZIPs.
- [ ] **Step 5: Native visual check (manual).** Needs Blender 5.2.2 with Online Access on and the Blender MCP connected.
  - Install `dist/helix_tools.zip`.
  - For each tool, capture `get_screenshot_of_area_as_image` of the sidebar at the default width and at about 200 px wide, in an empty scene and in a populated scene.
  - Confirm:
    - no clipped header buttons (Review Focus 4);
    - no blank enum buttons;
    - every main action visible as soon as its panel opens.
  - Save the captures to `docs/stills/ui-cleanup/`.
- [ ] **Step 6: Commit**

```bash
git add README.md docs addons suite tests
git commit -m "Document the streamlined sidebar and bump versions for the UI cleanup release"
```
