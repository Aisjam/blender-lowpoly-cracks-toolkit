"""Regression for source winding faults, open boundaries and modifier-built solids."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import load_addon
import bpy
import bmesh
import lp_cracks_toolkit as lp
lp.register()

def reset():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

def configure(obj):
    s = obj.stonewright
    s.boolean_solver = "EXACT"
    s.validation_mode = "REPAIR"
    s.unique_seed = False
    s.seed = 3
    s.cracks = 1
    s.crack_type = 'STRESS'
    s.path_mode = 'PLANAR'
    s.surface_filter = 'TOP'
    s.corner_chips = s.edge_chips = s.pits = 0
    s.size_mode = 'ABSOLUTE'
    s.length_units = .55
    s.width_units = .10
    s.depth_units = .12
    s.length_variation = 0
    return s

# A source named Plane with no modifiers, but inconsistent face winding.
reset()
bpy.ops.mesh.primitive_cube_add()
source = bpy.context.object
source.name = "Plane"
bm = bmesh.new()
bm.from_mesh(source.data)
face = next(f for f in bm.faces if f.normal.z < -.9)
bmesh.ops.reverse_faces(bm, faces=[face])
bm.to_mesh(source.data)
bm.free()
source.data.update()
original_polygons = [tuple(p.vertices) for p in source.data.polygons]
faults, epsilon, volume = lp.mesh_faults(source.data)
assert faults and volume
assert len(source.modifiers) == 0
configure(source)
# The new guard no longer treats pre-existing winding faults as new cutter holes.
assert bpy.ops.stonewright.generate() == {'FINISHED'}
assert not lp.new_mesh_faults(source.evaluated_get(bpy.context.evaluated_depsgraph_get()).data, faults, epsilon)
assert bpy.ops.stonewright.clear() == {'FINISHED'}
assert bpy.ops.stonewright.repair_copy() == {'FINISHED'}
repaired = bpy.context.object
assert repaired != source and repaired.name.startswith("Plane_Solid")
assert lp.mesh_issue_count(repaired.data) == 0
assert [tuple(p.vertices) for p in source.data.polygons] == original_polygons
assert source.hide_get()
assert bpy.ops.stonewright.generate() == {'FINISHED'}
assert lp.mesh_issue_count(repaired.evaluated_get(bpy.context.evaluated_depsgraph_get()).data, check_vertices=False) == 0

# An actual plane with a Solidify modifier must plan cuts on the evaluated solid.
reset()
bpy.ops.mesh.primitive_plane_add()
plane = bpy.context.object
solidify = plane.modifiers.new("Existing Solidify", 'SOLIDIFY')
solidify.thickness = .30
solidify.offset = 0
s = configure(plane)
s.depth_units = .05
bpy.context.view_layer.update()
assert bpy.ops.stonewright.generate() == {'FINISHED'}
assert plane.modifiers[0] == solidify
assert len(lp.owned_cutters(plane)) > 0
assert lp.mesh_issue_count(plane.evaluated_get(bpy.context.evaluated_depsgraph_get()).data, check_vertices=False) == 0
assert len(plane.data.polygons) == 1

# Open source: retain existing holes if possible and never accept new ones.
reset()
bpy.ops.mesh.primitive_cube_add()
obj = bpy.context.object
bm = bmesh.new()
bm.from_mesh(obj.data)
f = next(f for f in bm.faces if f.normal.z < -.9)
bmesh.ops.delete(bm,geom=[f],context='FACES_ONLY')
bm.to_mesh(obj.data)
bm.free()
obj.data.update()
s = configure(obj)
baseline, epsilon, volume = lp.mesh_faults(obj.data)
assert baseline and volume
assert bpy.ops.stonewright.generate() == {'FINISHED'}
result = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
assert not lp.new_mesh_faults(result, baseline, epsilon)
assert len(lp.owned_cutters(obj)) > 0
assert len(obj.data.polygons) == 5
assert bpy.ops.stonewright.bake() == {'FINISHED'}
assert not lp.new_mesh_faults(bpy.context.object.data, baseline, epsilon)
print("SOURCE GEOMETRY TEST PASSED",flush=True)
