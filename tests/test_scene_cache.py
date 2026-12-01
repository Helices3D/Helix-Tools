"""Scene cache: correctness after edits and a single shared handler set."""

import importlib
import unittest
import unittest.mock

import bpy

from test_integration import MODULE_NAMES
from test_tool_sidebar import _SidebarCase

cache = importlib.import_module("smart_empty._updates.scene_cache")
HANDLER_LISTS = ("depsgraph_update_post", "load_post", "undo_post", "redo_post")


def _count(handler):
    return {name: list(getattr(bpy.app.handlers, name)).count(handler)
            for name in HANDLER_LISTS}


class SceneCacheTests(unittest.TestCase):
    def setUp(self):
        cache.install()
        self.addCleanup(cache.uninstall)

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

    def test_uninstalled_get_never_caches(self):
        cache.uninstall()
        calls = []
        compute = lambda: calls.append(1) or len(calls)
        self.assertEqual(cache.get(bpy.context.scene, "k", compute), 1)
        self.assertEqual(cache.get(bpy.context.scene, "k", compute), 2)

    def test_object_changes_refresh_through_the_real_handler(self):
        scene = bpy.context.scene
        count = lambda: len(scene.objects)
        before = cache.get(scene, "n", count)
        obj = bpy.data.objects.new("Cache Temp", None)
        scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        self.assertEqual(cache.get(scene, "n", count), before + 1)
        bpy.data.objects.remove(obj)
        bpy.context.view_layer.update()
        self.assertEqual(cache.get(scene, "n", count), before)

    def test_undo_redo_and_load_fire_the_handler(self):
        state = cache._state()
        for name in ("undo_post", "redo_post", "load_post"):
            with self.subTest(handler=name):
                state.cache[("x", "k")] = 1
                for handler in getattr(bpy.app.handlers, name):
                    if handler is state.handler:
                        handler(None)
                self.assertEqual(state.cache, {})

    def test_handler_survives_factory_settings(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.assertEqual(_count(cache._state().handler),
                         dict.fromkeys(HANDLER_LISTS, 1))

    def test_install_is_idempotent(self):
        cache.install()
        cache.install()
        self.assertEqual(_count(cache._state().handler),
                         dict.fromkeys(HANDLER_LISTS, 1))


class SceneCacheHandlerOwnershipTests(_SidebarCase):
    def handler(self):
        return cache._state().handler

    def assert_handlers(self, expected):
        self.assertEqual(_count(self.handler()), dict.fromkeys(HANDLER_LISTS, expected))

    def test_handlers_follow_first_and_last_sidebar_owner(self):
        for _ in range(2):
            self.assert_handlers(0)
            first = self.acquire("jump_by_time")
            self.assert_handlers(1)
            second = self.acquire("smart_empty")
            self.assert_handlers(1)
            self.helpers["jump_by_time"].release(first)
            self.assert_handlers(1)
            self.helpers["smart_empty"].release(second)
            self.assert_handlers(0)

    def test_mixed_package_copies_share_one_handler_set(self):
        jump = self.helpers["jump_by_time"]
        empty = self.helpers["smart_empty"]
        a = self.acquire("jump_by_time", helper=jump)
        b = self.acquire("smart_empty", helper=empty)
        self.assert_handlers(1)
        # The copy that installed leaves first; another copy uninstalls last.
        jump.release(a)
        self.assert_handlers(1)
        empty.release(b)
        self.assert_handlers(0)
        # Reinstall through the other copy.
        c = self.acquire("smart_empty", helper=empty)
        self.assert_handlers(1)
        empty.release(c)
        self.assert_handlers(0)

    def test_failed_shared_registration_leaves_no_handlers(self):
        helper = self.helpers["jump_by_time"]
        with unittest.mock.patch.object(
                helper, "_register_shared", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                helper.acquire("jump_by_time", "failing-owner")
        self.assert_handlers(0)
        self.assertFalse(helper.runtime().owners)


if __name__ == "__main__":
    unittest.main()
