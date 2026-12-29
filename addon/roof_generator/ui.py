# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender settings and conversion; topology and validation belong to core."""

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
)

from .core.roof_types import ROOF_TYPES


class RoofSettings(bpy.types.PropertyGroup):
    roof_type: EnumProperty(
        name="Roof type",
        items=[(k, t.label, "") for k, t in ROOF_TYPES.items()],
        default="gable",
    )
    pitch: FloatProperty(name="Pitch", default=0.45, min=0.001, max=4)
    end_share: FloatProperty(
        name="Gable break",
        description="Where the end changes between slope and gable, as a share of "
        "its rise",
        default=0.5, min=0.05, max=0.95, subtype="FACTOR",
    )
    fold_pitch: FloatProperty(
        name="Pitch below the fold", default=1.5, min=0.001, max=10
    )
    fold_share: FloatProperty(
        name="Fold position",
        description="Share of the deepest horizontal run where the pitch changes",
        default=0.4, min=0.05, max=0.95, subtype="FACTOR",
    )
    eave_height: FloatProperty(name="Eave offset", default=0)
    seed: IntProperty(name="Generation seed", default=0)
    finish: BoolProperty(
        name="Finished roof",
        description="Build overhangs, thickness, ridge caps, gable walls and UVs "
        "around the roof surface",
        default=True,
    )
    eave_overhang: FloatProperty(name="Eave overhang", default=0.45, min=0, max=5, unit="LENGTH")
    verge_overhang: FloatProperty(name="Verge overhang", default=0.3, min=0, max=5, unit="LENGTH")
    thickness: FloatProperty(name="Thickness", default=0.1, min=0.001, max=2, unit="LENGTH")
    ridge_height: FloatProperty(name="Ridge cap height", default=0.04, min=0, max=2, unit="LENGTH")
    ridge_width: FloatProperty(name="Ridge cap width", default=0.24, min=0, max=2, unit="LENGTH")
    levels: BoolProperty(
        name="Level of detail copies",
        description="Add hidden children: LOD1 without ridge caps, LOD2 with the "
        "covering and gables only, which also serves as collision",
        default=False,
    )
    gable_walls: BoolProperty(name="Gable walls", default=True)
    building: BoolProperty(
        name="Outlines are storeys",
        description="Treat outlines that overlap in plan as the storeys of one "
        "building. Place each outline at the height of its eaves",
        default=False,
    )
    lower_type: EnumProperty(
        name="Lower roof type",
        description="Roof parts that lean on the wall of a higher storey",
        items=[(k, t.label, "") for k, t in ROOF_TYPES.items()],
        default="gable",
    )
    lower_pitch: FloatProperty(name="Lower roof pitch", default=0.3, min=0.001, max=4)
    debug_cells: BoolProperty(name="Color roof regions", default=False)
    tolerance: FloatProperty(
        name="Outline tolerance",
        description="Edges that agree within this distance are drawn on one line, "
        "parallel or square",
        default=0.01, min=0, max=0.5, precision=3, unit="LENGTH",
    )
    hide_source: BoolProperty(name="Hide source footprint", default=True)


class GenerateRoof(bpy.types.Operator):
    bl_idname = "roof_generator.generate"
    bl_label = "Generate roofs"
    bl_description = "Create a validated editable roof from supported planar footprints"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return (
            context.mode == "OBJECT"
            and context.active_object is not None
            and context.active_object.type == "MESH"
        )

    def execute(self, context):
        from .blender_output import generate_objects, RoofRequest
        from .core.finish import LEVELS, RoofFinish
        from .core.generation import GenerationSettings

        settings = context.scene.roof_generator
        try:
            sources = tuple(
                sorted(
                    (o for o in context.selected_objects if o.type == "MESH"),
                    key=lambda o: o.name,
                )
            )
            requests = tuple(
                RoofRequest(
                    o,
                    GenerationSettings(
                        settings.roof_type,
                        settings.pitch,
                        settings.eave_height,
                        settings.seed,
                        end_share=settings.end_share,
                        fold_pitch=settings.fold_pitch,
                        fold_share=settings.fold_share,
                    ),
                    lower_type=settings.lower_type,
                    lower_pitch=settings.lower_pitch,
                )
                for o in sources
            )
            generated = generate_objects(
                requests,
                building=settings.building,
                debug_cells=settings.debug_cells,
                hide_source=settings.hide_source,
                finish=RoofFinish(
                    settings.eave_overhang,
                    settings.verge_overhang,
                    settings.thickness,
                    settings.ridge_width,
                    settings.ridge_height,
                    settings.gable_walls,
                ) if settings.finish else None,
                tolerance=settings.tolerance,
                levels=LEVELS if settings.levels else 1,
            )
        except (ValueError, RuntimeError) as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        narrow = [o.name for o, _ in generated if o.get("roof_overhang_share", 1) < 1]
        if narrow:
            self.report({"WARNING"}, "No room for the whole overhang: " + ", ".join(narrow))
        self.report(
            {"INFO"},
            f"{len(generated)} roofs, {sum(len(o.data.polygons) for o,_ in generated)} planar faces",
        )
        return {"FINISHED"}


class RoofPanel(bpy.types.Panel):
    bl_label = "Roof Generator"
    bl_idname = "VIEW3D_PT_roof_generator"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Roof"

    def draw(self, context):
        settings = context.scene.roof_generator
        kinds = [ROOF_TYPES[settings.roof_type]]
        if settings.building:
            kinds.append(ROOF_TYPES[settings.lower_type])
        for key in (
            "roof_type",
            "pitch",
            *(("end_share",) if any(k.changes for k in kinds) else ()),
            *(("fold_pitch", "fold_share") if any(k.fold for k in kinds) else ()),
            "eave_height",
            "seed",
            "building",
            *(("lower_type", "lower_pitch") if settings.building else ()),
            "finish",
            *(
                ("eave_overhang", "verge_overhang", "thickness",
                 "ridge_height", "ridge_width", "gable_walls", "levels")
                if settings.finish else ("debug_cells",)
            ),
            "tolerance",
            "hide_source",
        ):
            self.layout.prop(settings, key)
        self.layout.operator("roof_generator.generate", icon="MESH_DATA")


from .base_mesh import CLASSES as BASE_MESH_CLASSES

CLASSES = (RoofSettings, GenerateRoof, RoofPanel) + BASE_MESH_CLASSES


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.roof_generator = PointerProperty(type=RoofSettings)
    from . import base_roof
    base_roof.register()


def unregister():
    from . import base_roof
    base_roof.unregister()
    del bpy.types.Scene.roof_generator
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
