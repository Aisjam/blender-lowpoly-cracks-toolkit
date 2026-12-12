"""Regression: wrapped Y damage on a thin, tiered cornice must not leave holes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import load_addon
import bpy
import bmesh
import lp_cracks_toolkit as lp

lp.register()
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
outline = [
    (-.5,0),(.5,0),(.5,2),(.85,2.5),(1.45,2.70),(1.45,2.86),
    (1.12,2.86),(1.12,3.02),(1.56,3.02),(1.56,3.18),(1.18,3.18),
    (1.18,3.34),(1.65,3.34),(1.65,3.50),(-1.65,3.50),(-1.65,3.34),
    (-1.18,3.34),(-1.18,3.18),(-1.56,3.18),(-1.56,3.02),(-1.12,3.02),
    (-1.12,2.86),(-1.45,2.86),(-1.45,2.70),(-.85,2.5),(-.5,2)
]
n = len(outline)
verts = [(x,y,z) for y in (-.65,.65) for x,z in outline]
faces = [tuple(range(n)),tuple(range(n,2*n))]
faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
obj = bpy.data.objects.new("Thin stepped cornice",lp.oriented_mesh("Thin ledges",verts,faces))
bpy.context.collection.objects.link(obj)
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

def volume(mesh):
    bm=bmesh.new()
    try:
        bm.from_mesh(mesh)
        return bm.calc_volume(signed=False)
    finally:
        bm.free()

base = volume(obj.data)
assert lp.mesh_issue_count(obj.data) == 0
s=obj.stonewright
s.boolean_solver="EXACT"
s.validation_mode="REPAIR"
s.unique_seed=False
s.seed=0
s.path_mode='WRAP'
s.crack_type='Y'
s.cracks=6
s.distribution='SPACED'
s.scatter_spacing=.3
s.size_mode='ABSOLUTE'
s.length_units=2.4
s.width_units=.13
s.depth_units=.20
s.length_variation=.3
s.branch_iterations=2
s.jaggedness=.95
s.pits=1
s.corner_chips=3
s.edge_chips=4

assert bpy.ops.stonewright.generate() == {'FINISHED'}
cutters = lp.owned_cutters(obj)
assert len(cutters) >= 6
assert all(lp.mesh_issue_count(c.data) == 0 for c in cutters)
bpy.context.view_layer.update()
result = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
assert lp.mesh_issue_count(result, check_vertices=False) == 0
assert len(result.polygons) > len(obj.data.polygons)
assert 0 < volume(result) < base
expected_volume = volume(result)
assert bpy.ops.stonewright.bake() == {'FINISHED'}
baked = bpy.context.object
assert lp.mesh_issue_count(baked.data, check_vertices=False) == 0
assert abs(volume(baked.data) - expected_volume) < 1e-5
assert not any(c.name.startswith("LP Cracks temporary") for c in bpy.data.collections)
print("THIN LEDGE WATERTIGHT CUTTER AND BAKE TEST PASSED",len(cutters),expected_volume,flush=True)
