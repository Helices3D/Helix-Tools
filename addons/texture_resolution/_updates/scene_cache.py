# SPDX-License-Identifier: GPL-3.0-or-later
"""Scene-derived values that panels can read while drawing without rescanning.

Every package copy of this module shares one cache and one handler set through
``sys.modules["_helix_tools_scene_cache_v1"]``. The shared sidebar installs the
handlers when its first owner arrives and removes them when the last one leaves;
while they are not installed, ``get`` computes without caching so an unregistered
caller can never see stale data.

The cache is shared by all packages, so callers prefix keys with their package
name (for example ``"smart_empty.count:<ptr>"``). Only plain values (ints, strs,
tuples of names) are cached, never RNA references, which dangle after undo.
"""

import sys
from types import ModuleType

import bpy


STATE_KEY = "_helix_tools_scene_cache_v1"
HANDLER_LISTS = ("depsgraph_update_post", "load_post", "undo_post", "redo_post")


def _state():
    state = sys.modules.get(STATE_KEY)
    if state is None:
        state = ModuleType(STATE_KEY)
        state.cache = {}
        state.installed = False

        # Persistent, or Blender drops it from every list on file load and on
        # read_factory_settings, silently ending invalidation.
        @bpy.app.handlers.persistent
        def handler(*_args):
            state.cache.clear()

        state.handler = handler
        sys.modules[STATE_KEY] = state
    return state


def invalidate(*_args):
    """Forget every cached value; this is also the handler body."""
    _state().cache.clear()


def get(scene, key, compute):
    """Return the cached value for ``(scene, key)``, computing it if needed."""
    state = _state()
    if not state.installed:
        return compute()
    cache_key = (scene.as_pointer(), key)
    try:
        return state.cache[cache_key]
    except KeyError:
        value = state.cache[cache_key] = compute()
        return value


def install():
    """Add the shared handler to each list once; safe from any package copy."""
    state = _state()
    for name in HANDLER_LISTS:
        handlers = getattr(bpy.app.handlers, name)
        if state.handler not in handlers:
            handlers.append(state.handler)
    state.cache.clear()
    state.installed = True


def uninstall():
    """Remove every occurrence of the shared handler from all lists."""
    state = _state()
    state.installed = False
    for name in HANDLER_LISTS:
        handlers = getattr(bpy.app.handlers, name)
        while state.handler in handlers:
            handlers.remove(state.handler)
    state.cache.clear()
