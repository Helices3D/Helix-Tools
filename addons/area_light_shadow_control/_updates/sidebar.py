# SPDX-License-Identifier: GPL-3.0-or-later
"""One compact sidebar shared by independently installed Helix extensions.

The registered panels and visibility values live outside individual packages,
so disabling the first extension does not remove another extension's parent.
Drawing and panel polling only read this small runtime; configuration is loaded
once and written atomically only when the user changes a visibility checkbox.
"""

import json
import os
from pathlib import Path
import sys
import tempfile
from types import ModuleType

import bpy
from bpy.props import BoolProperty, PointerProperty

from . import scene_cache, ui


RUNTIME_KEY = "_helix_tools_sidebar_runtime_v1"
ROOT_PANEL_ID = "HELIX_TOOLS_PT_main"
SELECTOR_PANEL_ID = "HELIX_TOOLS_PT_tool_selector"
SETTINGS_CLASS_ID = "HELIX_TOOLS_PG_sidebar"
SETTINGS_PROPERTY = "helix_tools_sidebar"
TOOL_IDS = (
    "jump_by_time", "smart_empty", "camera_timeline_culler",
    "area_light_shadow_control", "hair_contact_culler", "cloth_cache_manager",
    "texture_resolution",
)
TOOL_LABELS = dict(zip(TOOL_IDS, (
    "Jump By Time", "Smart Empty", "Camera Timeline Culler", "Light Control",
    "Hair Contact Culler", "Cloth Cache Manager", "Texture Resolution",
)))
SETTINGS_FIELDS = {tool: f"show_{tool}" for tool in TOOL_IDS}
CONFIG_VERSION = 1
MAX_CONFIG_BYTES = 64 * 1024


def runtime():
    """Return the process-wide state without accessing scenes or user files."""
    state = sys.modules.get(RUNTIME_KEY)
    if state is None:
        state = ModuleType(RUNTIME_KEY)
        state.owners = {}
        state.visibility = dict.fromkeys(TOOL_IDS, True)
        state.saved_visibility = {}
        state.classes = ()
        state.registered_classes = []
        state.owned_property = None
        state.config_loaded = False
        state.config_path = None
        state.persistence_error = ""
        sys.modules[RUNTIME_KEY] = state
    return state


def _config_path():
    directory = bpy.utils.user_resource('CONFIG')
    if not directory:
        raise OSError("Blender user configuration is unavailable")
    return Path(directory) / "helix_tools" / "sidebar.json"


def _load_configuration(state):
    if state.config_loaded:
        return
    state.config_loaded = True
    try:
        state.config_path = _config_path()
        if not state.config_path.exists():
            return
        if state.config_path.stat().st_size > MAX_CONFIG_BYTES:
            raise ValueError("Sidebar configuration is too large")
        # Bound the read as well as the initial stat if another process changes
        # the file between those operations.
        with state.config_path.open("rb") as handle:
            payload = handle.read(MAX_CONFIG_BYTES + 1)
        if len(payload) > MAX_CONFIG_BYTES:
            raise ValueError("Sidebar configuration is too large")
        document = json.loads(payload.decode("utf-8"))
        if (not isinstance(document, dict)
                or type(document.get("version")) is not int
                or document["version"] != CONFIG_VERSION
                or not isinstance(document.get("tools"), dict)):
            raise ValueError("Unsupported sidebar configuration")
        tools = document["tools"]
        # Exact booleans prevent strings such as "false" from showing a tool.
        if any(not isinstance(key, str) or type(value) is not bool
               for key, value in tools.items()):
            raise ValueError("Invalid sidebar visibility values")
        state.saved_visibility = dict(tools)
        state.visibility.update({tool: tools[tool] for tool in TOOL_IDS if tool in tools})
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        state.persistence_error = "Could not load saved choices."


def _save_configuration(state):
    temporary = None
    try:
        if state.config_path is None:
            state.config_path = _config_path()
        directory = state.config_path.parent
        directory.mkdir(parents=True, exist_ok=True)
        tools = {**state.saved_visibility, **state.visibility}
        # Close the temporary file before replacing the target on Windows.
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory,
            prefix=".sidebar-", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump({"version": CONFIG_VERSION, "tools": tools}, handle,
                      ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temporary, state.config_path)
        temporary = None
        state.saved_visibility = tools
        state.persistence_error = ""
    except (OSError, UnicodeError, ValueError, TypeError):
        # The checkbox still works for this session if storage is unavailable.
        state.persistence_error = "Could not save choices."
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def visible(tool_id, context=None):
    """Cheap panel poll; hiding a tool never changes its scene effects."""
    return bool(runtime().visibility.get(tool_id, False))


def _visibility_getter(tool):
    def get(settings):
        return visible(tool)
    return get


def _visibility_setter(tool):
    def set_value(settings, value):
        state = runtime()
        value = bool(value)
        if state.visibility[tool] != value:
            state.visibility[tool] = value
            _save_configuration(state)
    return set_value


def _redraw(settings, context):
    """Request sidebar redraws after a click, never during panel polling."""
    manager = getattr(context, "window_manager", None)
    if manager is not None:
        for window in manager.windows:
            screen = window.screen
            if screen is not None:
                for area in screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()


def _make_classes():
    annotations = {
        SETTINGS_FIELDS[tool]: BoolProperty(
            name=TOOL_LABELS[tool], default=True,
            description=(f"Show {TOOL_LABELS[tool]} in the Helix Tools sidebar; "
                         "hiding its menu keeps the add-on and its scene effects enabled"),
            get=_visibility_getter(tool), set=_visibility_setter(tool), update=_redraw,
        )
        for tool in TOOL_IDS
    }
    settings = type(SETTINGS_CLASS_ID, (bpy.types.PropertyGroup,), {
        "__module__": __name__, "__annotations__": annotations,
    })

    class HELIX_TOOLS_PT_main(bpy.types.Panel):
        bl_idname = ROOT_PANEL_ID
        bl_label = "Helix Tools"
        bl_space_type = 'VIEW_3D'
        bl_region_type = 'UI'
        bl_category = "Helix Tools"
        bl_order = 0

        @classmethod
        def poll(cls, context):
            return bool(runtime().owners)

        def draw_header_preset(self, context):
            self.layout.popover(panel=SELECTOR_PANEL_ID, text="", icon='FILTER')
            ui.tool_header(self.layout, docs="README.md")

        def draw(self, context):
            state = runtime()
            if not any(state.visibility[tool] for tool in state.owners.values()):
                self.layout.label(text="No tools selected.", icon='INFO')

    class HELIX_TOOLS_PT_tool_selector(bpy.types.Panel):
        bl_idname = SELECTOR_PANEL_ID
        bl_label = "Show Tools"
        bl_space_type = 'VIEW_3D'
        bl_region_type = 'HEADER'
        bl_options = {'HIDE_HEADER'}
        bl_ui_units_x = 13

        @classmethod
        def poll(cls, context):
            return bool(runtime().owners)

        def draw(self, context):
            layout = self.layout
            layout.use_property_split = False
            layout.use_property_decorate = False
            state = runtime()
            settings = getattr(context.window_manager, SETTINGS_PROPERTY, None)
            if settings is not None:
                active = set(state.owners.values())
                for tool in TOOL_IDS:
                    if tool in active:
                        layout.prop(settings, SETTINGS_FIELDS[tool])
            if state.persistence_error:
                layout.separator()
                layout.label(text=state.persistence_error, icon='ERROR')

    return settings, HELIX_TOOLS_PT_main, HELIX_TOOLS_PT_tool_selector


def _registered_class(cls):
    base = bpy.types.Panel if issubclass(cls, bpy.types.Panel) else bpy.types.PropertyGroup
    identifier = cls.bl_idname if base is bpy.types.Panel else cls.__name__
    return base.bl_rna_get_subclass_py(identifier, None)


def _unregister_shared(state):
    failures = []
    if (state.owned_property is not None
            and bpy.types.WindowManager.__dict__.get(SETTINGS_PROPERTY) is state.owned_property):
        try:
            delattr(bpy.types.WindowManager, SETTINGS_PROPERTY)
        except Exception as error:
            failures.append(error)
        else:
            state.owned_property = None
    elif state.owned_property is not None:
        # An unrelated replacement belongs to its owner, not this runtime.
        state.owned_property = None
    for cls in reversed(tuple(state.registered_classes)):
        try:
            if _registered_class(cls) is cls:
                bpy.utils.unregister_class(cls)
        except Exception as error:
            failures.append(error)
        else:
            state.registered_classes.remove(cls)
    if failures:
        raise RuntimeError("Helix Tools sidebar cleanup is incomplete") from failures[0]
    # Recreate class closures on the next enable after an automatic update.
    state.classes = ()


def _register_shared(state):
    if state.registered_classes or state.owned_property is not None:
        # A failed earlier cleanup can be retried without adopting foreign RNA.
        _unregister_shared(state)
    identifiers = (
        (bpy.types.PropertyGroup, SETTINGS_CLASS_ID),
        (bpy.types.Panel, ROOT_PANEL_ID),
        (bpy.types.Panel, SELECTOR_PANEL_ID),
    )
    if (hasattr(bpy.types.WindowManager, SETTINGS_PROPERTY)
            or any(base.bl_rna_get_subclass_py(identifier, None) is not None
                   for base, identifier in identifiers)):
        raise RuntimeError("Another add-on is using the Helix Tools sidebar identifiers")
    _load_configuration(state)
    state.classes = _make_classes()
    try:
        for cls in state.classes:
            bpy.utils.register_class(cls)
            state.registered_classes.append(cls)
        setattr(bpy.types.WindowManager, SETTINGS_PROPERTY,
                PointerProperty(type=state.classes[0]))
        state.owned_property = bpy.types.WindowManager.__dict__[SETTINGS_PROPERTY]
    except Exception:
        _unregister_shared(state)
        raise


def acquire(tool_id, owner_token):
    """Acquire the parent before registering a tool's child panels."""
    if tool_id not in TOOL_IDS:
        raise ValueError("Unknown Helix sidebar tool")
    state = runtime()
    if owner_token in state.owners:
        if state.owners[owner_token] != tool_id:
            raise RuntimeError("A Helix sidebar owner cannot acquire a different tool")
        return
    if tool_id in state.owners.values():
        raise RuntimeError("Another copy of this Helix sidebar tool is already enabled")
    if not state.owners:
        _register_shared(state)
        try:
            scene_cache.install()
        except Exception:
            scene_cache.uninstall()
            _unregister_shared(state)
            raise
    elif (len(state.registered_classes) != 3
          or any(_registered_class(cls) is not cls for cls in state.classes)
          or bpy.types.WindowManager.__dict__.get(SETTINGS_PROPERTY) is not state.owned_property):
        raise RuntimeError("The enabled Helix Tools sidebar has incomplete registration")
    state.owners[owner_token] = tool_id


def release(owner_token):
    """Release only owned state, after unregistering the tool's child panels."""
    state = runtime()
    if owner_token not in state.owners:
        return
    if len(state.owners) == 1:
        _unregister_shared(state)
        scene_cache.uninstall()
    del state.owners[owner_token]
