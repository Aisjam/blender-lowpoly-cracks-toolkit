"""Fast mode retains all planned cutters and supports runtime solver selection."""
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

import time
s = obj.stonewright
assert s.boolean_solver == "FLOAT"
assert s.validation_mode == "OFF"
bpy.ops.stonewright.preset(preset="RUINED")
s.unique_seed = False
s.seed = 0
s.path_mode = "WRAP"
s.crack_type = "Y"
s.branch_iterations = 2
plan = lp.plan_damage(obj, s, allow_open=True)
assert len(plan) >= 20
# Calling either validator in fast mode should fail this test.
old_faults, old_issues = lp.mesh_faults, lp.mesh_issue_count
def unexpected(*a, **kw):
    raise AssertionError("Fast mode unexpectedly ran validation")
lp.mesh_faults = lp.mesh_issue_count = unexpected
try:
    start = time.perf_counter()
    assert bpy.ops.stonewright.generate() == {'FINISHED'}
    elapsed = time.perf_counter() - start
    assert len(lp.owned_cutters(obj)) == len(plan)
    assert len(lp.damage_mods(obj)) == len(plan)
    assert all(m.solver == lp.resolve_solver("FLOAT") for m in lp.damage_mods(obj))
finally:
    lp.mesh_faults, lp.mesh_issue_count = old_faults, old_issues
print("FAST MODE", len(plan), "of", len(plan), "planned cutters", round(elapsed, 3), "seconds")
assert bpy.ops.stonewright.clear() == {'FINISHED'}

# Use a smaller model to verify all selectable solver modes.
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
bpy.ops.mesh.primitive_cube_add()
obj = bpy.context.object
s = obj.stonewright
s.cracks=1
s.corner_chips=s.edge_chips=s.pits=0
s.unique_seed=False
for selected in ("FLOAT", "EXACT", "MANIFOLD"):
    s.boolean_solver=selected
    s.validation_mode="OFF"
    assert bpy.ops.stonewright.generate() == {'FINISHED'}
    assert len(lp.damage_mods(obj)) == 1
    assert lp.damage_mods(obj)[0].solver == lp.resolve_solver(selected)
    if selected=="MANIFOLD" and "MANIFOLD" in lp.available_solvers():
        assert lp.damage_mods(obj)[0].solver == "MANIFOLD"
    assert bpy.ops.stonewright.clear() == {'FINISHED'}

# Force a validation failure in Report Only; the cut must remain.
s.boolean_solver="EXACT"
s.validation_mode="REPORT"
old_issues = lp.mesh_issue_count
lp.mesh_issue_count = lambda *a, **kw: 1
try:
    assert bpy.ops.stonewright.generate() == {'FINISHED'}
    assert len(lp.damage_mods(obj)) == 1
finally:
    lp.mesh_issue_count=old_issues
print("SOLVER AND VALIDATION MODE TESTS PASSED")
