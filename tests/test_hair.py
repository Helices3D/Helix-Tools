"""Native hair trimming and workflow regressions in a disposable Blender process."""

import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import bpy
import hair_contact_culler as hair

from _hair_fixtures import evaluated_data, make_garment, make_hair, positions, prepared_inputs, select_objects

ROOT = Path(__file__).resolve().parents[1]

INPUT_CASES = (
    ("catmull_rom", "Hair must use Poly curves (Edit Mode › Curves › Set Curve Type › Poly)"),
    ("no_radius", "Hair needs a radius attribute"),
    ("two_materials", "Hair must use one material"),
    ("non_uniform_scale", "Apply the hair object's scale first"),
    ("shared_data", "Hair data is shared with another object"),
)


class HairRenderProbe(bpy.types.RenderEngine):
    """Inspect actual render geometry without an expensive or device-specific render."""
    bl_idname = "HELIX_TEST_HAIR_RENDER"
    bl_label = "Helix Test Hair Render"
    bl_use_preview = False
    source = None
    captured = []

    def render(self, depsgraph):
        data = self.source.evaluated_get(depsgraph).data
        self.captured.append((depsgraph.mode, len(data.curves), len(data.points)))
        result = self.begin_result(0, 0, 4, 4)
        self.end_result(result)


class HairCullingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        hair.register()

    @classmethod
    def tearDownClass(cls):
        hair.unregister()

    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def build(self, count=1):
        source, garment = make_hair(count=count), make_garment()
        self.source_baseline = (positions(source.data),
                                [point.value for point in source.data.attributes["radius"].data],
                                source.data)
        select_objects(source, garment)  # A garment may be active; selection order is unrestricted.
        self.assertEqual(bpy.ops.helix.hair_cull_build(), {"FINISHED"})
        meta = hair.find_bundle(source)
        self.assertIsNotNone(meta)
        return source, garment, meta

    def assertPoints(self, actual, expected):
        self.assertEqual(len(actual), len(expected))
        for point, target in zip(actual, expected):
            for coordinate, value in zip(point, target):
                self.assertAlmostEqual(coordinate, value, places=5)

    def test_root_prefix_source_preservation_and_restore(self):
        source, garment, meta = self.build()
        original, original_radii, source_data = self.source_baseline
        settings = meta.helix_hair_cull
        endpoint = 1.5 - 0.1 - settings.allowance
        data = evaluated_data(source)
        self.assertEqual(len(data.curves), 1)
        self.assertPoints(positions(data), [(0, 0, 0), (1, 1, 0), (endpoint, 2 - endpoint, 0)])
        self.assertAlmostEqual(data.attributes["radius"].data[-1].value, 0.1, places=6)
        self.assertPoints(positions(source.data), original)
        self.assertEqual([p.value for p in source.data.attributes["radius"].data], original_radii)
        self.assertIs(source.data, source_data)

        # Reversing the root keeps only the contiguous portion toward the last point.
        settings.root_mode = "LAST"
        self.assertFalse(settings.valid)
        self.assertEqual(bpy.ops.helix.hair_cull_build(), {"FINISHED"})
        endpoint = 1.5 + 0.1 + settings.allowance
        self.assertPoints(positions(evaluated_data(source)), [(endpoint, 2 - endpoint, 0), (2, 0, 0), (3, 1, 0)])
        prefix, metadata_name, group_name = settings.prefix, meta.name, settings.group.name
        self.assertEqual(bpy.ops.helix.hair_cull_remove(), {"FINISHED"})
        self.assertPoints(positions(evaluated_data(source)), original)
        self.assertEqual([p.value for p in source.data.attributes["radius"].data], original_radii)
        self.assertFalse(any(attr.name.startswith(prefix) for attr in source.data.attributes))
        self.assertNotIn(metadata_name, bpy.data.objects)
        self.assertNotIn(group_name, bpy.data.node_groups)
        self.assertFalse(source.modifiers)
        self.assertFalse(garment.hide_viewport or garment.hide_render)

    def test_original_and_viewport_modes_preserve_full_render_detail(self):
        source, garment, meta = self.build(count=10)
        settings = meta.helix_hair_cull
        camera = bpy.data.objects.new("Test Camera", bpy.data.cameras.new("Test Camera"))
        scene = bpy.context.scene
        scene.collection.objects.link(camera)
        scene.camera = camera
        scene.render.resolution_x = scene.render.resolution_y = 4
        scene.render.resolution_percentage = 100
        original_engine = scene.render.engine
        HairRenderProbe.source = source
        bpy.utils.register_class(HairRenderProbe)
        try:
            scene.render.engine = HairRenderProbe.bl_idname
            for mode in ("FULL", "LOW", "OFF"):
                settings.mode = mode
                points = len(evaluated_data(source).points)
                if mode == "FULL":
                    self.assertEqual(points, 30)
                elif mode == "LOW":
                    self.assertGreater(points, 0)
                    self.assertLess(points, 30)
                else:
                    self.assertEqual(points, 0)
                HairRenderProbe.captured.clear()
                self.assertEqual(bpy.ops.render.render(), {"FINISHED"})
                self.assertEqual(HairRenderProbe.captured, [("RENDER", 10, 30)])
            settings.preview_original = True
            self.assertEqual(settings.mode, "OFF")
            self.assertEqual(len(evaluated_data(source).points), 40)
            HairRenderProbe.captured.clear()
            self.assertEqual(bpy.ops.render.render(), {"FINISHED"})
            self.assertEqual(HairRenderProbe.captured, [("RENDER", 10, 30)])
            settings.items[0].render = False
            HairRenderProbe.captured.clear()
            self.assertEqual(bpy.ops.render.render(), {"FINISHED"})
            self.assertEqual(HairRenderProbe.captured, [("RENDER", 10, 40)])
        finally:
            scene.render.engine = original_engine
            bpy.utils.unregister_class(HairRenderProbe)
            HairRenderProbe.source = None

    def test_garment_list_invalidation_and_rebuild_uses_list(self):
        source, garment, meta = self.build()
        settings = meta.helix_hair_cull
        early = make_garment("Earlier Contact", x=0.5)
        select_objects(source, early)
        self.assertEqual(bpy.ops.helix.hair_cull_add_items(), {"FINISHED"})
        self.assertEqual([item.obj for item in settings.items], [garment, early])
        self.assertFalse(settings.valid)
        self.assertEqual(len(evaluated_data(source).points), 4)
        self.assertEqual(bpy.ops.helix.hair_cull_build(), {"FINISHED"})
        endpoint = 0.5 - 0.1 - settings.allowance
        self.assertPoints(positions(evaluated_data(source)), [(0, 0, 0), (endpoint, endpoint, 0)])
        self.assertEqual(bpy.ops.helix.hair_cull_remove_item(index=1), {"FINISHED"})
        self.assertFalse(settings.valid)
        self.assertEqual(len(evaluated_data(source).points), 4)
        # The removed item remains selected; rebuilding must use the saved list.
        self.assertEqual(bpy.ops.helix.hair_cull_build(), {"FINISHED"})
        self.assertEqual([item.obj for item in settings.items], [garment])
        self.assertEqual(len(evaluated_data(source).points), 3)
        source.data.attributes["position"].data[1].vector = (1, 2, 0)
        source.data.update_tag()
        hair.sync(meta, deep=True)
        self.assertFalse(settings.valid)
        self.assertEqual(len(evaluated_data(source).points), 4)
        self.assertEqual(bpy.ops.helix.hair_cull_build(), {"FINISHED"})
        endpoint = 1.5 - 0.1 - settings.allowance
        self.assertPoints(positions(evaluated_data(source)), [(0, 0, 0), (1, 2, 0), (endpoint, 4 - 2 * endpoint, 0)])
        self.assertFalse(early.hide_viewport or early.hide_render)

    def prepared_inputs(self, case):
        return prepared_inputs(case)

    def test_build_is_disabled_with_the_first_input_problem(self):
        source, garment = self.prepared_inputs("valid")
        self.assertIsNone(hair.input_problem(source, [garment]))
        self.assertTrue(bpy.ops.helix.hair_cull_build.poll())
        for case, message in INPUT_CASES:
            with self.subTest(case=case):
                bpy.ops.wm.read_factory_settings(use_empty=True)
                source, garment = self.prepared_inputs(case)
                self.assertEqual(hair.input_problem(source, [garment]), message)
                self.assertFalse(bpy.ops.helix.hair_cull_build.poll())
                self.assertIsNone(hair.find_bundle(source))

    def test_build_still_guards_against_input_problems(self):
        source, garment = self.prepared_inputs("catmull_rom")
        with self.assertRaises(hair.InputError) as caught:
            hair.compile_bundle(hair.create_bundle(source, [garment]))
        self.assertEqual(str(caught.exception), INPUT_CASES[0][1])

    def test_no_version_phrasing_in_messages(self):
        self.assertNotIn("Version 0.2", Path(hair.__file__).read_text())

    def test_remove_setup_asks_first(self):
        wm = SimpleNamespace(invoke_confirm=mock.Mock(return_value={"RUNNING_MODAL"}))
        self.assertEqual(hair.HC_OT_remove.invoke(mock.Mock(), SimpleNamespace(window_manager=wm), None),
                         {"RUNNING_MODAL"})
        wm.invoke_confirm.assert_called_once()
        kwargs = wm.invoke_confirm.call_args.kwargs
        self.assertEqual((kwargs["title"], kwargs["confirm_text"]), ("Remove Hair Trim Setup?", "Remove"))

    def test_versions_agree(self):
        folder = ROOT / "addons/hair_contact_culler"
        version = ".".join(str(part) for part in hair.bl_info["version"])
        manifest = tomllib.loads((folder / "blender_manifest.toml").read_text())
        self.assertEqual(manifest["version"], version)
        self.assertIn(f"- Version: `{version}`", (folder / "PROVENANCE.md").read_text())
        self.assertIn(f"hair_contact_culler-{version}.zip", (folder / "WORKFLOW.md").read_text())
        for name in ("README.md", "WORKFLOW.md"):
            self.assertNotIn("0.2.1", (folder / name).read_text())

    def test_setup_actions_need_a_setup_for_the_selected_hair(self):
        source, garment = make_hair(), make_garment()
        select_objects(source, garment)
        self.assertFalse(bpy.ops.helix.hair_cull_remove.poll())
        self.assertFalse(bpy.ops.helix.hair_cull_validate.poll())
        self.assertEqual(bpy.ops.helix.hair_cull_build(), {"FINISHED"})
        self.assertTrue(bpy.ops.helix.hair_cull_remove.poll())
        self.assertTrue(bpy.ops.helix.hair_cull_validate.poll())
        select_objects(garment)
        self.assertFalse(bpy.ops.helix.hair_cull_remove.poll())
        select_objects(source)
        self.assertEqual(bpy.ops.helix.hair_cull_remove(), {"FINISHED"})
        self.assertFalse(bpy.ops.helix.hair_cull_remove.poll())

    def test_rebuild_reports_a_garment_moved_to_another_scene(self):
        source, garment, meta = self.build()
        other = bpy.data.scenes.new("Other Scene")
        other.collection.objects.link(garment)
        bpy.context.scene.collection.objects.unlink(garment)
        bpy.context.view_layer.update()
        self.assertEqual(hair.build_readiness(bpy.context),
                         (False, "Garments must be in the same scene as the hair."))
        self.assertFalse(bpy.ops.helix.hair_cull_build.poll())

    def test_validate_is_undoable(self):
        self.assertIn("UNDO", hair.HC_OT_validate.bl_options)


if __name__ == "__main__":
    unittest.main()
