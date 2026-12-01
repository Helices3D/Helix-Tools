"""Exercise the shared native sidebar, its ownership, and saved tool choices.

The suite uses real Blender RNA and the separately mirrored standalone helpers.
Only layout construction is traced; every test keeps configuration in its own
temporary directory so saved choices cannot affect the user's Blender profile.
"""

import importlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import bpy

import test_sidebar
from test_integration import MODULE_NAMES, PUBLIC_OPERATORS

ROOT = Path(__file__).resolve().parents[1]


def _viewport_panels(module):
    return tuple(
        value for value in vars(module).values()
        if isinstance(value, type) and value.__module__ == module.__name__
        and issubclass(value, bpy.types.Panel)
        and getattr(value, "bl_space_type", None) == "VIEW_3D"
    )


def _registered_panel(identifier):
    return bpy.types.Panel.bl_rna_get_subclass_py(identifier, None)


class _Layout:
    """Trace root/popover controls without making scene data available."""

    def __init__(self):
        self.properties = []
        self.popovers = []
        self.labels = []
        self.operators = []

    def row(self, **kwargs):
        return self

    def column(self, **kwargs):
        return self

    def box(self, **kwargs):
        return self

    def label(self, **kwargs):
        self.labels.append(kwargs)

    def prop(self, owner, identifier, **kwargs):
        if owner.bl_rna.properties.get(identifier) is None:
            raise AssertionError(f"Unknown native visibility property: {identifier}")
        self.properties.append((identifier, kwargs))

    def popover(self, **kwargs):
        self.popovers.append(kwargs)

    def operator(self, identifier, **kwargs):
        self.operators.append((identifier, kwargs))
        return SimpleNamespace(url="")

    def separator(self, **kwargs):
        pass


class _SidebarCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = {name: importlib.import_module(name) for name in MODULE_NAMES}
        cls.helpers = {
            name: importlib.import_module(f"{name}._updates.sidebar")
            for name in MODULE_NAMES
        }
        cls.helper = cls.helpers[MODULE_NAMES[0]]

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="helix-sidebar-tests-")
        self.config = Path(self.directory.name)
        self.enabled = []
        self.tokens = []
        native_user_resource = bpy.utils.user_resource

        def user_resource(resource_type, *, path="", create=False):
            if resource_type != 'CONFIG':
                return native_user_resource(resource_type, path=path, create=create)
            target = self.config / path
            if create:
                target.mkdir(parents=True, exist_ok=True)
            return str(target)

        self.config_patch = mock.patch.object(bpy.utils, "user_resource", side_effect=user_resource)
        self.config_patch.start()
        self.addCleanup(self.config_patch.stop)
        self.addCleanup(self.directory.cleanup)
        state = self.helper.runtime()
        self.previous_configuration = {
            key: getattr(state, key)
            for key in ("config_loaded", "config_path", "saved_visibility", "visibility", "persistence_error")
        }
        self.addCleanup(self._restore_configuration)
        self.addCleanup(self._cleanup)
        self.assertFalse(state.owners, "Previous test leaked sidebar owners")
        self.reset_configuration()

    def reset_configuration(self):
        """Simulate a fresh Blender session, after all owners have released RNA."""
        state = self.helper.runtime()
        self.assertFalse(state.owners)
        state.config_loaded = False
        state.config_path = None
        state.saved_visibility = {}
        state.visibility = dict.fromkeys(self.helper.TOOL_IDS, True)
        state.persistence_error = ""

    def _restore_configuration(self):
        for key, value in self.previous_configuration.items():
            setattr(self.helper.runtime(), key, value)

    def _cleanup(self):
        while self.enabled:
            self.enabled.pop().unregister()
        while self.tokens:
            helper, token = self.tokens.pop()
            helper.release(token)

    def acquire(self, tool_id, *, helper=None, token=None):
        helper = helper or self.helpers[tool_id]
        token = token or f"sidebar-regression:{tool_id}:{len(self.tokens)}"
        helper.acquire(tool_id, token)
        self.tokens.append((helper, token))
        return token

    def enable(self, name):
        module = self.modules[name]
        module.register()
        self.enabled.append(module)
        return module

    @property
    def settings(self):
        return getattr(bpy.context.window_manager, self.helper.SETTINGS_PROPERTY)

    def set_visible(self, name, value):
        setattr(self.settings, self.helper.SETTINGS_FIELDS[name], value)

    def assert_root(self):
        root = _registered_panel(self.helper.ROOT_PANEL_ID)
        self.assertIsNotNone(root)
        self.assertTrue(root.is_registered)
        self.assertEqual(root.bl_label, "Helix Tools")
        self.assertEqual(root.bl_category, "Helix Tools")
        self.assertEqual(root.bl_space_type, "VIEW_3D")
        self.assertEqual(root.bl_region_type, "UI")
        return root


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


class SharedSidebarOwnershipTests(_SidebarCase):
    def test_mirrored_helpers_share_one_root_and_survive_first_owner_removal(self):
        tokens = []
        root = None
        for name in MODULE_NAMES:
            with self.subTest(addon=name):
                tokens.append((self.helpers[name], self.acquire(name)))
                current = self.assert_root()
                if root is None:
                    root = current
                self.assertIs(current, root)
                self.assertIs(self.helpers[name].runtime(), self.helper.runtime())
        self.assertEqual(set(self.helper.runtime().owners.values()), set(MODULE_NAMES))
        first_helper, first_token = tokens.pop(0)
        first_helper.release(first_token)
        self.assertIs(self.assert_root(), root)
        self.assertNotIn(first_token, self.helper.runtime().owners)
        self.assertEqual(set(self.helper.runtime().owners.values()), set(MODULE_NAMES[1:]))
        for helper, token in reversed(tokens):
            helper.release(token)
        self.assertIsNone(_registered_panel(self.helper.ROOT_PANEL_ID))
        self.assertIsNone(_registered_panel(self.helper.SELECTOR_PANEL_ID))
        self.assertIsNone(bpy.types.PropertyGroup.bl_rna_get_subclass_py(
            self.helper.SETTINGS_CLASS_ID, None,
        ))
        self.assertFalse(hasattr(bpy.types.WindowManager, self.helper.SETTINGS_PROPERTY))
        self.assertFalse(self.helper.runtime().owners)

    def test_repeated_acquire_release_is_idempotent(self):
        token = self.acquire(MODULE_NAMES[0])
        root = self.assert_root()
        self.helper.acquire(MODULE_NAMES[0], token)
        self.assertEqual(len(self.helper.runtime().owners), 1)
        self.assertIs(self.assert_root(), root)
        self.helper.release("unknown-sidebar-owner")
        self.assertIs(self.assert_root(), root)
        self.helper.release(token)
        self.helper.release(token)
        self.assertFalse(self.helper.runtime().owners)
        self.assertIsNone(_registered_panel(self.helper.ROOT_PANEL_ID))

    def test_duplicate_tool_and_repurposed_owner_are_rejected_without_adopting_rna(self):
        token = self.acquire(MODULE_NAMES[0])
        root = self.assert_root()
        owners = dict(self.helper.runtime().owners)
        with self.assertRaises(RuntimeError):
            self.helpers[MODULE_NAMES[1]].acquire(MODULE_NAMES[1], token)
        with self.assertRaises(RuntimeError):
            self.helper.acquire(MODULE_NAMES[0], "another-copy-owner")
        self.helper.release("another-copy-owner")
        self.assertEqual(self.helper.runtime().owners, owners)
        self.assertIs(self.assert_root(), root)
        with self.assertRaises(ValueError):
            self.helper.acquire("unrecognized-tool", "unknown-tool-owner")
        self.assertEqual(self.helper.runtime().owners, owners)

    def test_foreign_root_panel_is_preserved_when_acquisition_is_rejected(self):
        foreign = type(self.helper.ROOT_PANEL_ID, (bpy.types.Panel,), {
            "bl_idname": self.helper.ROOT_PANEL_ID,
            "bl_label": "Foreign panel",
            "bl_space_type": 'VIEW_3D',
            "bl_region_type": 'UI',
            "bl_category": "Foreign",
            "draw": lambda self, context: None,
        })
        bpy.utils.register_class(foreign)
        try:
            with self.assertRaises(RuntimeError):
                self.helper.acquire(MODULE_NAMES[0], "foreign-collision-owner")
            self.helper.release("foreign-collision-owner")
            self.assertIs(_registered_panel(self.helper.ROOT_PANEL_ID), foreign)
            self.assertFalse(self.helper.runtime().owners)
            self.assertFalse(hasattr(bpy.types.WindowManager, self.helper.SETTINGS_PROPERTY))
        finally:
            bpy.utils.unregister_class(foreign)

    def test_partial_helper_registration_rolls_back_owned_rna(self):
        original_register = bpy.utils.register_class
        calls = []

        def fail_second_class(cls):
            calls.append(cls)
            if len(calls) == 2:
                raise RuntimeError("Injected selector registration failure")
            return original_register(cls)

        with mock.patch.object(bpy.utils, "register_class", side_effect=fail_second_class):
            with self.assertRaisesRegex(RuntimeError, "Injected selector registration failure"):
                self.helper.acquire(MODULE_NAMES[0], "failed-helper-owner")
        self.helper.release("failed-helper-owner")
        self.assertFalse(self.helper.runtime().owners)
        self.assertIsNone(_registered_panel(self.helper.ROOT_PANEL_ID))
        self.assertIsNone(_registered_panel(self.helper.SELECTOR_PANEL_ID))
        self.assertFalse(hasattr(bpy.types.WindowManager, self.helper.SETTINGS_PROPERTY))
        self.acquire(MODULE_NAMES[0])
        self.assert_root()

    def test_later_tool_registration_failure_preserves_existing_tool_and_root(self):
        first = self.enable(MODULE_NAMES[0])
        root = self.assert_root()
        existing_owners = dict(self.helper.runtime().owners)
        existing_definition = bpy.types.WindowManager.__dict__[self.helper.SETTINGS_PROPERTY]
        failing = self.modules[MODULE_NAMES[1]]
        original_register = bpy.utils.register_class

        def fail_tool_class(cls):
            if cls.__module__ == failing.__name__:
                raise RuntimeError("Injected later tool registration failure")
            return original_register(cls)

        with mock.patch.object(bpy.utils, "register_class", side_effect=fail_tool_class):
            with self.assertRaisesRegex(RuntimeError, "Injected later tool registration failure"):
                failing.register()
        failing.unregister()
        self.assertEqual(self.helper.runtime().owners, existing_owners)
        self.assertIs(self.assert_root(), root)
        self.assertIs(bpy.types.WindowManager.__dict__[self.helper.SETTINGS_PROPERTY], existing_definition)
        self.assertTrue(all(panel.is_registered for panel in _viewport_panels(first)))


class SidebarToolVisibilityTests(_SidebarCase):
    def test_root_panel_starts_open_and_links_docs(self):
        self.enable("jump_by_time")
        root = _registered_panel(self.helper.ROOT_PANEL_ID)
        self.assertNotIn("DEFAULT_CLOSED", getattr(root, "bl_options", set()))
        layout = _Layout()
        root.draw_header_preset(SimpleNamespace(layout=layout), bpy.context)
        self.assertEqual(layout.popovers[0]["panel"], self.helper.SELECTOR_PANEL_ID)
        self.assertIn("wm.url_open", [identifier for identifier, _ in layout.operators])

    def test_each_tool_is_a_collapsed_child_of_the_single_root(self):
        for name in MODULE_NAMES:
            module = self.enable(name)
            panels = _viewport_panels(module)
            roots = [panel for panel in panels
                     if getattr(panel, "bl_parent_id", "") == self.helper.ROOT_PANEL_ID]
            with self.subTest(addon=name):
                self.assertEqual(len(roots), 1)
                self.assertIn('DEFAULT_CLOSED', roots[0].bl_options)
                self.assertTrue(roots[0].poll(bpy.context))
                self.assertTrue(self.helper.visible(name, bpy.context))
        self.assert_root()
        light = self.modules["area_light_shadow_control"]
        roots = [panel for panel in _viewport_panels(light)
                 if panel.bl_parent_id == self.helper.ROOT_PANEL_ID]
        for panel in _viewport_panels(light):
            if panel not in roots:
                self.assertEqual(panel.bl_parent_id, roots[0].bl_idname)

    def test_visibility_toggles_only_target_tool_and_keeps_operations_and_data(self):
        for name in MODULE_NAMES:
            self.enable(name)
        roots = {
            name: next(panel for panel in _viewport_panels(module)
                       if panel.bl_parent_id == self.helper.ROOT_PANEL_ID)
            for name, module in self.modules.items()
        }
        scene = bpy.context.scene
        scene.jbt_offset = 137
        original_texture_settings = scene.helix_texture_resolution.as_pointer()
        classes = {name: tuple(_viewport_panels(module)) for name, module in self.modules.items()}
        for hidden in MODULE_NAMES:
            with self.subTest(hidden=hidden):
                self.set_visible(hidden, False)
                for name, root in roots.items():
                    self.assertEqual(root.poll(bpy.context), name != hidden)
                    self.assertEqual(self.helper.visible(name, bpy.context), name != hidden)
                    self.assertTrue(all(panel.is_registered for panel in classes[name]))
                if hidden == "area_light_shadow_control":
                    for child in classes[hidden]:
                        # Native subpanels inherit visibility from their parent.
                        if child is not roots[hidden]:
                            self.assertEqual(child.bl_parent_id, roots[hidden].bl_idname)
                            self.assertFalse(roots[hidden].poll(bpy.context))
                for identifier in PUBLIC_OPERATORS:
                    namespace, operation = identifier.split(".", 1)
                    self.assertIsNotNone(getattr(getattr(bpy.ops, namespace), operation).get_rna_type())
                self.assertEqual(scene.jbt_offset, 137)
                self.assertEqual(scene.helix_texture_resolution.as_pointer(), original_texture_settings)
                self.set_visible(hidden, True)
                self.assertTrue(roots[hidden].poll(bpy.context))

    def test_hiding_every_tool_keeps_the_selector_reachable(self):
        for name in MODULE_NAMES:
            self.enable(name)
            self.set_visible(name, False)
        root = self.assert_root()
        if hasattr(root, "poll"):
            self.assertTrue(root.poll(bpy.context))
        selector = _registered_panel(self.helper.SELECTOR_PANEL_ID)
        self.assertIsNotNone(selector)
        layout = _Layout()
        selector.draw(SimpleNamespace(layout=layout), bpy.context)
        self.assertEqual({name for name, _ in layout.properties}, set(self.helper.SETTINGS_FIELDS.values()))
        self.set_visible("texture_resolution", True)
        texture = next(panel for panel in _viewport_panels(self.modules["texture_resolution"])
                       if panel.bl_parent_id == self.helper.ROOT_PANEL_ID)
        self.assertTrue(texture.poll(bpy.context))

    def test_selector_only_lists_currently_enabled_tools(self):
        enabled = ("smart_empty", "texture_resolution")
        for name in enabled:
            self.enable(name)
        selector = _registered_panel(self.helper.SELECTOR_PANEL_ID)
        layout = _Layout()
        selector.draw(SimpleNamespace(layout=layout), bpy.context)
        self.assertEqual({name for name, _ in layout.properties}, {
            self.helper.SETTINGS_FIELDS[name] for name in enabled
        })
        self.assertFalse(layout.operators, "Visibility choices should not disable native add-ons")

    def test_root_selector_and_visibility_polls_do_not_touch_files_or_scene(self):
        for name in MODULE_NAMES:
            self.enable(name)
        root = self.assert_root()
        selector = _registered_panel(self.helper.SELECTOR_PANEL_ID)
        context = SimpleNamespace(window_manager=bpy.context.window_manager)
        layout = _Layout()
        forbidden = AssertionError("Sidebar redraw must not perform file or scene work")
        with mock.patch("builtins.open", side_effect=forbidden), \
                mock.patch.object(Path, "open", side_effect=forbidden), \
                mock.patch.object(Path, "read_text", side_effect=forbidden), \
                mock.patch.object(Path, "write_text", side_effect=forbidden), \
                mock.patch.object(bpy.utils, "user_resource", side_effect=forbidden):
            for _ in range(10):
                root.draw(SimpleNamespace(layout=layout), context)
                root.draw_header_preset(SimpleNamespace(layout=layout), context)
                selector.draw(SimpleNamespace(layout=layout), context)
                for name, module in self.modules.items():
                    self.assertTrue(self.helpers[name].visible(name, context))
                    panel = next(item for item in _viewport_panels(module)
                                 if item.bl_parent_id == self.helper.ROOT_PANEL_ID)
                    self.assertTrue(panel.poll(context))
        self.assertTrue(layout.popovers)
        self.assertTrue(all(item["panel"] == self.helper.SELECTOR_PANEL_ID for item in layout.popovers))


class SidebarSavedChoicesTests(_SidebarCase):
    @property
    def config_file(self):
        return self.config / "helix_tools" / "sidebar.json"

    def write_configuration(self, document):
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.config_file.write_text(json.dumps(document), encoding="utf-8")

    def test_enablement_uses_defaults_without_writing_configuration(self):
        self.acquire("jump_by_time")
        self.assertEqual(self.helper.runtime().config_path, self.config_file)
        for tool in MODULE_NAMES:
            self.assertTrue(getattr(self.settings, self.helper.SETTINGS_FIELDS[tool]))
            self.assertTrue(self.helper.visible(tool))
        self.assertFalse(self.config_file.exists())
        self.set_visible("jump_by_time", True)
        self.assertFalse(self.config_file.exists(), "Unchanged values should not write user files")

    def test_saved_global_choices_survive_restart_and_temporarily_absent_tools(self):
        self.write_configuration({"version": 1, "tools": {
            "jump_by_time": False, "texture_resolution": False, "future_tool": False,
        }})
        self.acquire("smart_empty")
        self.assertFalse(self.helper.visible("jump_by_time"))
        self.assertFalse(self.helper.visible("texture_resolution"))
        self.assertTrue(self.helper.visible("smart_empty"))
        self.set_visible("smart_empty", False)
        saved = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["version"], 1)
        self.assertEqual(saved["tools"]["future_tool"], False)
        self.assertEqual(saved["tools"]["texture_resolution"], False)
        self.assertEqual(saved["tools"]["smart_empty"], False)
        self.assertTrue(all(type(value) is bool for value in saved["tools"].values()))
        self._cleanup()
        self.reset_configuration()
        self.acquire("texture_resolution")
        self.assertFalse(self.helper.visible("texture_resolution"))
        self.assertFalse(self.helper.visible("jump_by_time"))
        self.assertFalse(self.helper.visible("smart_empty"))
        self.assertTrue(self.helper.visible("cloth_cache_manager"))
        self.assertFalse(self.helper.runtime().persistence_error)

    def test_corrupt_or_non_boolean_configuration_falls_back_safely(self):
        malformed = (
            "not json", "[]", "null",
            json.dumps({"version": True, "tools": {"jump_by_time": False}}),
            json.dumps({"version": 2, "tools": {"jump_by_time": False}}),
            json.dumps({"version": 1, "tools": []}),
            *(json.dumps({"version": 1, "tools": {
                "jump_by_time": False, "texture_resolution": value,
            }}) for value in ("false", 0, 1, None, [], {})),
        )
        for text in malformed:
            with self.subTest(document=text):
                self.config_file.parent.mkdir(parents=True, exist_ok=True)
                self.config_file.write_text(text, encoding="utf-8")
                self.acquire("jump_by_time")
                self.assert_root()
                self.assertTrue(all(self.helper.visible(tool) for tool in MODULE_NAMES))
                self.assertTrue(self.helper.runtime().persistence_error)
                self._cleanup()
                self.reset_configuration()

    def test_oversized_configuration_is_rejected_before_reading_it(self):
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.config_file.write_text(" " * (self.helper.MAX_CONFIG_BYTES + 1), encoding="utf-8")
        with mock.patch.object(Path, "open", side_effect=AssertionError("Oversized input was read")):
            self.acquire("jump_by_time")
        self.assertTrue(self.helper.visible("jump_by_time"))
        self.assertTrue(self.helper.runtime().persistence_error)

    def test_deeply_nested_configuration_cannot_prevent_enablement(self):
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.config_file.write_text("[" * 2000 + "null" + "]" * 2000, encoding="utf-8")
        self.acquire("jump_by_time")
        self.assert_root()
        self.assertTrue(self.helper.visible("jump_by_time"))
        self.assertTrue(self.helper.runtime().persistence_error)

    def test_failed_save_keeps_session_choice_and_no_temporary_file(self):
        self.acquire("texture_resolution")
        (self.config / "helix_tools").write_text("This path cannot be a directory", encoding="utf-8")
        self.set_visible("texture_resolution", False)
        self.assertFalse(self.helper.visible("texture_resolution"))
        self.assertFalse(getattr(self.settings, self.helper.SETTINGS_FIELDS["texture_resolution"]))
        self.assertTrue(self.helper.runtime().persistence_error)
        self.assertEqual(tuple(self.config.glob(".sidebar-*.tmp")), ())
        (self.config / "helix_tools").unlink()
        self.set_visible("texture_resolution", True)
        self.assertTrue(self.helper.visible("texture_resolution"))
        self.assertFalse(self.helper.runtime().persistence_error)
        self.assertTrue(self.config_file.is_file())

    def test_atomic_save_failure_preserves_last_valid_file_and_removes_temporary_file(self):
        self.acquire("jump_by_time")
        self.set_visible("jump_by_time", False)
        original = self.config_file.read_bytes()
        with mock.patch.object(self.helper.os, "replace", side_effect=OSError("Injected replace failure")):
            self.set_visible("jump_by_time", True)
        self.assertTrue(self.helper.visible("jump_by_time"))
        self.assertEqual(self.config_file.read_bytes(), original)
        self.assertEqual(tuple(self.config_file.parent.glob(".sidebar-*.tmp")), ())
        self.assertTrue(self.helper.runtime().persistence_error)
