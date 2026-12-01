# SPDX-License-Identifier: GPL-3.0-or-later
"""Batch cache control for cloth cages and other objects with Cloth physics.

Adapted from Cloth Cache Manager 1.1, by Gemini and Helices3D.
"""

bl_info = {
    "name": "Cloth Cache Manager",
    "author": "Gemini + Executive Produced by Helices3D",
    "version": (1, 7, 0),
    "blender": (5, 2, 2),
    "location": "3D View > Sidebar > Helix Tools",
    "description": "Manage cloth-cage caches for reliable timeline navigation",
    "category": "Physics",
}

from dataclasses import dataclass, field
import re

import bpy
from bpy.props import BoolProperty, PointerProperty

from ._groups import GROUP_PROPERTY_NAME, cloth_groups, model_override_poll
from ._settings import configure_preferences, set_confirmation_enabled, should_confirm_reset
from ._updates.ui import primary, section, setup_layout, tool_header
from ._updates import create_updater, scene_cache, sidebar as _sidebar

_PACKAGE = __package__.rsplit(".", 1)[-1]

_UPDATER = create_updater(__package__, __file__)
_SIDEBAR_OWNER = object()
_UPDATER_REGISTERED = False


PROPERTY_NAME = "cloth_tool_selected"


@dataclass
class BatchResult:
    """Counts are per cloth modifier's active point cache, rather than objects."""

    processed: int = 0
    skipped: int = 0
    failed: int = 0
    unchanged: int = 0
    details: list[str] = field(default_factory=list)


def _cache_label(obj, modifier):
    return f"{obj.name} / {modifier.name}"


def _object_skip_reason(context, obj):
    """Use the same editability and view-layer scope for batch controls."""
    if obj.name not in context.view_layer.objects:
        return "excluded from the current view layer"
    if not obj.is_editable:
        return "linked or non-editable object"
    if obj.data is not None and not obj.data.is_editable:
        return "linked or non-editable mesh data"
    return None


def cached_frame_count(cache):
    """Read Blender's current cache summary; an unknown summary stays unknown.

    The point-cache API does not expose an in-memory frame collection. Its
    native info summary begins with the number of stored frames. Require that
    count instead of trusting bake_from_cache(), which also 'bakes' zero frames.
    """
    info = cache.info.strip()
    if not info:
        return 0
    # Japanese joins the frame count directly to its translated label. Do not
    # require English wording or whitespace after the number.
    match = re.match(r"^(\d+)", info)
    return int(match.group(1)) if match else None


def cloth_targets(context, objects=None):
    """Return checked, editable scene cloth modifiers in the current view layer.

    Every modifier is considered, including hidden modifiers. No selection or
    visibility is changed to make excluded or linked objects accessible.
    ``objects`` lets the panel pass cages it resolved from cached names.
    """
    if getattr(context, "scene", None) is None or getattr(context, "view_layer", None) is None:
        raise ValueError("A scene and active view layer are required")
    targets, skipped = [], []
    for obj in (context.scene.objects if objects is None else objects):
        if not getattr(obj, PROPERTY_NAME, False):
            continue
        modifiers = [modifier for modifier in obj.modifiers if modifier.type == "CLOTH"]
        if not modifiers:
            continue
        reason = _object_skip_reason(context, obj)
        for modifier in modifiers:
            if reason:
                skipped.append(f"{_cache_label(obj, modifier)}: skipped ({reason})")
            elif modifier.point_cache.use_external:
                skipped.append(f"{_cache_label(obj, modifier)}: skipped (external cache is read-only to this tool)")
            else:
                targets.append((obj, modifier))
    return targets, skipped


def _run_cache_operator(context, obj, modifier, action):
    """Run the native cache operator without changing actual object selection."""
    operator = bpy.ops.ptcache.bake_from_cache if action == "BAKE" else bpy.ops.ptcache.free_bake
    with context.temp_override(
        id=obj, object=obj, active_object=obj, point_cache=modifier.point_cache,
    ):
        if not operator.poll():
            raise RuntimeError("Blender's point-cache operator is unavailable for this cache")
        return operator()


def process_caches(context, action):
    """Process checked caches, continue after individual failures, report truthfully.

    BAKE promotes already simulated frames only. RESET frees existing bakes and
    invalidates transient simulation data with Blender's dependency-graph tag;
    it does not change cloth settings or advance the scene timeline.
    """
    if action not in {"BAKE", "RESET"}:
        raise ValueError("Unknown cache action; expected BAKE or RESET")
    if getattr(context, "mode", "OBJECT") != "OBJECT":
        raise ValueError("Use Object Mode for batch cloth cache operations")
    targets, skipped = cloth_targets(context)
    result = BatchResult(skipped=len(skipped), details=skipped)
    for obj, modifier in targets:
        label = _cache_label(obj, modifier)
        try:
            cache = modifier.point_cache
            frames = cached_frame_count(cache)
            was_baked = cache.is_baked
            if action == "BAKE":
                if was_baked:
                    result.unchanged += 1
                    continue
                if cache.is_outdated:
                    result.skipped += 1
                    result.details.append(f"{label}: skipped (cache is outdated; simulate it again first)")
                    continue
                if frames is None:
                    result.skipped += 1
                    result.details.append(f"{label}: skipped (cannot verify that cached frames exist)")
                    continue
                if frames == 0:
                    result.skipped += 1
                    result.details.append(f"{label}: skipped (no cached frames; play the simulation first)")
                    continue
            else:
                if not was_baked and frames is None:
                    result.skipped += 1
                    result.details.append(f"{label}: skipped (cannot verify that cached frames exist)")
                    continue
                if not was_baked and (frames == 0 or cache.is_outdated):
                    result.unchanged += 1
                    continue

            if action == "RESET" and not obj.evaluated_get(context.evaluated_depsgraph_get()).is_evaluated:
                # The point-cache poll also succeeds for globally disabled
                # objects, but their data tag does not invalidate cache data.
                # Check before freeing a bake so skipped objects keep it.
                result.skipped += 1
                result.details.append(
                    f"{label}: skipped (enable the object's viewport monitor before resetting)"
                )
                continue

            response = _run_cache_operator(context, obj, modifier, action)
            if "FINISHED" not in response:
                raise RuntimeError("Blender cancelled the cache operation")
            if action == "BAKE":
                if not cache.is_baked:
                    raise RuntimeError("Blender did not mark this cache as baked")
            else:
                if cache.is_baked:
                    raise RuntimeError("Blender did not free this bake")
                # free_bake() alone leaves an existing memory cache reusable.
                # Tagging data marks it outdated without the original script's
                # quality +/- trick, which corrupts quality at its upper limit.
                obj.update_tag(refresh={"DATA"})
                context.view_layer.update()
                # At the simulation start, evaluation consumes the outdated
                # flag while clearing all cached frames. Either state proves
                # the old simulation data is no longer reusable.
                if (frames not in {None, 0} and not cache.is_outdated
                        and cached_frame_count(cache) != 0):
                    raise RuntimeError("Blender did not invalidate the existing simulation cache")
            result.processed += 1
        except Exception as error:
            result.failed += 1
            result.details.append(f"{label}: failed ({error})")
    return result


def summary(processed, unchanged, skipped, failed, *, verb="Baked"):
    """One line of counts; zero counts other than ``processed`` are omitted."""
    parts = [f"{verb} {processed}"]
    for count, word in ((unchanged, "unchanged"), (skipped, "skipped"), (failed, "failed")):
        if count:
            parts.append(f"{count} {word}")
    return " · ".join(parts)


MAX_REPORTED_ITEMS = 3


def _report_batch(operator, context, action):
    try:
        result = process_caches(context, action)
    except (ValueError, RuntimeError) as error:
        operator.report({"WARNING"}, str(error))
        return {"CANCELLED"}
    if not (result.processed or result.unchanged or result.skipped or result.failed):
        operator.report({"WARNING"}, "Check at least one cage")
        return {"CANCELLED"}
    parts = [summary(result.processed, result.unchanged, result.skipped, result.failed,
                     verb="Baked" if action == "BAKE" else "Reset")]
    parts.extend(result.details[:MAX_REPORTED_ITEMS])
    if len(result.details) > MAX_REPORTED_ITEMS:
        parts.append(f"+{len(result.details) - MAX_REPORTED_ITEMS} more")
    severity = {"WARNING"} if result.failed or result.skipped else {"INFO"}
    operator.report(severity, "\n".join(parts))
    return {"FINISHED"} if result.processed or result.unchanged else {"CANCELLED"}


class CLOTH_OT_BakeFromCache(bpy.types.Operator):
    """Keep only existing simulated frames as a bake; does not simulate missing frames"""

    bl_idname = "cloth_manager.bake_from_cache"
    bl_label = "Cache to Bake"
    bl_description = (
        "Keep the existing simulated frames as bakes for every checked object's Cloth modifiers; "
        "play from each cache's start frame first. Missing frames are not simulated"
    )
    bl_options = {"REGISTER"}

    def execute(self, context):
        return _report_batch(self, context, "BAKE")


class CLOTH_OT_ResetBakes(bpy.types.Operator):
    """Free cloth bakes and invalidate simulation data; other physics on these objects may also need resimulation"""

    bl_idname = "cloth_manager.reset_bakes"
    bl_label = "Reset Bakes"
    bl_options = {"REGISTER"}

    dont_show_again: BoolProperty(
        name="Don't show again",
        description="Skip this warning for future resets; restore it in the add-on's preferences",
        default=False, options={"SKIP_SAVE"},
    )

    def invoke(self, context, event):
        if not should_confirm_reset(context):
            return self.execute(context)
        self.dont_show_again = False
        return context.window_manager.invoke_props_dialog(self, width=420, confirm_text="Reset Cloth Caches")

    def draw(self, context):
        layout = self.layout
        layout.label(text="Free bakes and invalidate checked cloth caches?", icon="QUESTION")
        layout.label(text="Cloth settings and scene selection stay unchanged.")
        layout.label(text="Other physics caches on these objects may also", icon="INFO")
        layout.label(text="be invalidated and need resimulation.")
        layout.label(text="Undo cannot restore a freed bake; simulate it again.")
        layout.label(text="Disk cache files can be regenerated on playback.")
        layout.separator()
        layout.prop(self, "dont_show_again")

    def execute(self, context):
        response = _report_batch(self, context, "RESET")
        if "FINISHED" in response and self.dont_show_again:
            set_confirmation_enabled(context, False)
        return response


class CLOTH_OT_SetIncluded(bpy.types.Operator):
    bl_idname = "cloth_manager.set_included"
    bl_label = "Set Cloth Inclusion"
    bl_options = {"REGISTER", "UNDO"}

    include: BoolProperty(default=True, options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, properties):
        action = "Check" if properties.include else "Uncheck"
        return (
            f"{action} every editable cloth object in the current view layer for batch cache actions; "
            "Blender object selection and physics settings are unchanged"
        )

    @classmethod
    def poll(cls, context):
        return getattr(context, "scene", None) is not None and getattr(context, "view_layer", None) is not None

    def execute(self, context):
        objects = [obj for obj in context.scene.objects if any(
            modifier.type == "CLOTH" for modifier in obj.modifiers
        )]
        editable = [obj for obj in objects if _object_skip_reason(context, obj) is None]
        if not editable:
            self.report({"WARNING"}, "No editable cloth objects in the current view layer")
            return {"CANCELLED"}
        changed = 0
        for obj in editable:
            if getattr(obj, PROPERTY_NAME) != self.include:
                setattr(obj, PROPERTY_NAME, self.include)
                changed += 1
        action = "Checked" if self.include else "Unchecked"
        self.report({"INFO"}, f"{action} {len(editable)} cloth objects; {changed} changed")
        return {"FINISHED"}


def _cage_groups(scene):
    """Cached plain-value groups: (label, section_id, is_rig, cage names)."""
    def compute():
        return tuple(
            (group.label, group.key, group.model is not None and group.model.type == "ARMATURE",
             tuple(obj.name for obj in group.objects))
            for group in cloth_groups(scene)
        )
    return scene_cache.get(scene, "cloth_cache_manager.groups", compute)


def _cage_object(context, name):
    """Resolve a cached cage name through the view layer's flat object list.

    ``scene.objects.get`` walks the whole collection tree and is markedly slower,
    so it is only the fallback for cages outside the current view layer (for
    example in an excluded collection).
    """
    obj = context.view_layer.objects.get(name)
    return obj if obj is not None else context.scene.objects.get(name)


def _model_override_changed(obj, context):
    """A Model override changes grouping without a depsgraph update; drop cached groups."""
    scene_cache.invalidate()


def _cloth_modifiers(obj):
    return [modifier for modifier in obj.modifiers if modifier.type == "CLOTH"]


def _draw_cache_toggles(row, modifier):
    row.prop(modifier, "show_viewport", text="", icon=(
        "RESTRICT_VIEW_OFF" if modifier.show_viewport else "RESTRICT_VIEW_ON"
    ))
    row.prop(modifier, "show_render", text="", icon=(
        "RESTRICT_RENDER_OFF" if modifier.show_render else "RESTRICT_RENDER_ON"
    ))


def _status_text(cache):
    status = "Baked" if cache.is_baked else "Unbaked"
    return status + (" · outdated" if cache.is_outdated else "")


class VIEW3D_PT_ClothManager(bpy.types.Panel):
    bl_idname = "VIEW3D_PT_ClothManager"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Helix Tools"
    bl_label = "Cloth Cache Manager"
    bl_order = 60

    bl_parent_id = _sidebar.ROOT_PANEL_ID
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return _sidebar.visible("cloth_cache_manager", context)

    def draw_header_preset(self, context):
        tool_header(self.layout, docs="docs/usage.md#cloth-cache-manager", menu="CLOTH_MT_more")

    def draw(self, context):
        layout = self.layout
        setup_layout(layout)
        scene = context.scene
        groups = _cage_groups(scene)
        if not groups:
            layout.label(text="Add Cloth physics to an object to begin", icon="INFO")
            return
        # Names come from the cache; objects are resolved by name, not scanned.
        resolved = [[_cage_object(context, name) for name in names] for *_, names in groups]
        resolved = [[obj for obj in objects if obj is not None] for objects in resolved]
        cages = [obj for objects in resolved for obj in objects]
        included = [obj for obj in cages if getattr(obj, PROPERTY_NAME, False)]
        modifiers = [modifier for obj in included for modifier in _cloth_modifiers(obj)]
        baked = sum(modifier.point_cache.is_baked for modifier in modifiers)
        outdated = sum(modifier.point_cache.is_outdated for modifier in modifiers)
        layout.label(text=f"{len(included)} of {len(cages)} cages · {baked} baked · {outdated} outdated",
                     icon="MOD_CLOTH")
        targets, _ = cloth_targets(context, cages)
        in_object_mode = context.mode == "OBJECT"
        primary(layout, CLOTH_OT_BakeFromCache.bl_idname, icon="FILE_TICK",
                enabled=in_object_mode and bool(targets))
        reset = layout.column()
        reset.enabled = in_object_mode and bool(targets)
        reset.operator(CLOTH_OT_ResetBakes.bl_idname, icon="FILE_REFRESH")
        if not in_object_mode:
            layout.label(text="Use Object Mode", icon="INFO")
        elif not included:
            layout.label(text="Check at least one cage", icon="INFO")
        elif not targets:
            layout.label(text="Checked cages are unavailable", icon="INFO")

        for (label, key, is_rig, _), objects in zip(groups, resolved):
            body = section(layout, f"{label} ({len(objects)})",
                           icon="ARMATURE_DATA" if is_rig else "OUTLINER_OB_MESH",
                           package=_PACKAGE, section_id=key)
            if body is None:
                continue
            for obj in objects:
                column = body.column(align=True)
                cloths = _cloth_modifiers(obj)
                row = column.row(align=True)
                row.use_property_split = False
                row.enabled = obj.is_editable
                row.prop(obj, PROPERTY_NAME, text=obj.name)
                for index, modifier in enumerate(cloths):
                    cache = modifier.point_cache
                    icon = "FILE_TICK" if cache.is_baked else "FILE_CACHE"
                    if len(cloths) == 1:
                        row.label(text=_status_text(cache), icon=icon)
                        _draw_cache_toggles(row, modifier)
                    else:
                        line = column.row(align=True)
                        line.enabled = obj.is_editable
                        line.separator(factor=2.0)
                        line.label(text=modifier.name, icon="MOD_CLOTH")
                        line.label(text=_status_text(cache), icon=icon)
                        _draw_cache_toggles(line, modifier)

        options = section(layout, "Options", icon="PREFERENCES", package=_PACKAGE,
                          section_id="options", default_closed=True)
        if options is not None:
            active = context.object
            if active is not None and _cloth_modifiers(active):
                options.prop(active, GROUP_PROPERTY_NAME)
            else:
                options.label(text="Select a cloth cage")


class CLOTH_MT_more(bpy.types.Menu):
    """Rare and maintenance actions, opened from the Cloth Cache Manager header."""
    bl_idname = "CLOTH_MT_more"
    bl_label = "More"

    def draw(self, context):
        layout = self.layout
        layout.operator(CLOTH_OT_SetIncluded.bl_idname, text="Check All", icon="CHECKBOX_HLT").include = True
        layout.operator(CLOTH_OT_SetIncluded.bl_idname, text="Uncheck All", icon="CHECKBOX_DEHLT").include = False


CLASSES = (CLOTH_OT_BakeFromCache, CLOTH_OT_ResetBakes, CLOTH_OT_SetIncluded, CLOTH_MT_more,
           VIEW3D_PT_ClothManager)
classes = CLASSES  # Preserve the supplied script's public class collection.
_registered_classes = []
_owned_properties = {}


def _registered_type(cls):
    if issubclass(cls, bpy.types.Operator):
        namespace, name = cls.bl_idname.split(".", 1)
        identifier = f"{namespace.upper()}_OT_{name}"
        return bpy.types.Operator.bl_rna_get_subclass_py(identifier, None)
    base = bpy.types.Menu if issubclass(cls, bpy.types.Menu) else bpy.types.Panel
    return base.bl_rna_get_subclass_py(cls.bl_idname, None)


def register():
    global _UPDATER_REGISTERED
    if _registered_classes:
        return
    if (any(hasattr(bpy.types.Object, name) for name in (PROPERTY_NAME, GROUP_PROPERTY_NAME))
            or any(_registered_type(cls) for cls in CLASSES)):
        raise RuntimeError("Disable the older or duplicate Cloth Cache Manager before enabling this copy")
    try:
        configure_preferences(_UPDATER)
        _UPDATER.register()
        _UPDATER_REGISTERED = True
        _sidebar.acquire("cloth_cache_manager", _SIDEBAR_OWNER)
        for cls in CLASSES:
            bpy.utils.register_class(cls)
            _registered_classes.append(cls)
        setattr(bpy.types.Object, PROPERTY_NAME, BoolProperty(
            name="Include in Cloth Cache Actions",
            description="Include every Cloth modifier on this object; independent of Blender object selection",
            default=True,
        ))
        # Keep the original Python definition alive. RNA wrappers compare by
        # address, which Blender can reuse after another add-on replaces it.
        _owned_properties[PROPERTY_NAME] = bpy.types.Object.__dict__[PROPERTY_NAME]
        setattr(bpy.types.Object, GROUP_PROPERTY_NAME, PointerProperty(
            name="Model",
            description="Override automatic grouping with the model or rig this cage affects; clear to detect automatically",
            type=bpy.types.Object, poll=model_override_poll, update=_model_override_changed,
        ))
        _owned_properties[GROUP_PROPERTY_NAME] = bpy.types.Object.__dict__[GROUP_PROPERTY_NAME]
    except Exception:
        unregister()
        raise


def unregister():
    global _UPDATER_REGISTERED
    if _UPDATER_REGISTERED:
        _UPDATER.unregister()
        _UPDATER_REGISTERED = False
    for name, definition in tuple(_owned_properties.items()):
        if bpy.types.Object.__dict__.get(name) is definition:
            delattr(bpy.types.Object, name)
        _owned_properties.pop(name)
    for cls in reversed(_registered_classes):
        if _registered_type(cls) is cls:
            bpy.utils.unregister_class(cls)
    _registered_classes.clear()
    _sidebar.release(_SIDEBAR_OWNER)


if __name__ == "__main__":
    register()
