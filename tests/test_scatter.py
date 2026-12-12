import sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent / "tests"))
import load_addon
import bpy,bmesh,lp_cracks_toolkit as sw
from mathutils import Vector
sw.register()
obj=bpy.context.object
obj.dimensions=(8,1.2,5)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
s=obj.stonewright
s.boolean_solver="EXACT"
s.validation_mode="REPAIR"
s.unique_seed=False
s.distribution='SPACED'; s.crack_type='RANDOM'; s.cracks=18
s.scatter_spacing=1.0; s.surface_filter='WALLS'
s.size_mode='ABSOLUTE'; s.length_units=1.4; s.width_units=.09; s.depth_units=.09
s.corner_chips=s.edge_chips=s.pits=0
s.branch_iterations=2
bm=bmesh.new(); bm.from_mesh(obj.data); bm.normal_update()
faces=[f for f in bm.faces if sw.face_allowed(f,s)]
def roots():
    return sw.scatter_roots(bm,faces,s,sw.rng_for(obj,s))
first=roots(); second=roots()
assert len(first)==18
assert all(abs(f.normal.z)<=.5 for f,p in first)
assert all((p-q).length>=s.scatter_spacing-1e-6 for i,(f,p) in enumerate(first) for _,q in first[:i])
assert [tuple(p) for f,p in first]==[tuple(p) for f,p in second]
s.count_mode='DENSITY'; s.scatter_density=.1; s.scatter_spacing=0
assert len(roots())==round(sum(f.calc_area() for f in faces)*.1)
s.count_mode='COUNT'; s.scatter_spacing=100
assert len(roots())==1
bm.free()
s.scatter_spacing=1.
s.crack_type='Y'; s.branch_probability=0
assert len(sw.plan_damage(obj,s))==18
s.branch_probability=1; s.crack_type='RANDOM'
assert bpy.ops.stonewright.generate()=={'FINISHED'}
dg=bpy.context.evaluated_depsgraph_get()
bm=bmesh.new(); bm.from_mesh(obj.evaluated_get(dg).data)
print('Wall scatter:', len(bm.faces),'faces',bm.calc_volume(), 'volume',sum(not e.is_manifold for e in bm.edges),'non-manifold edges')
assert 0<bm.calc_volume()<48.0001
assert all(e.is_manifold for e in bm.edges)
bm.free()
assert bpy.ops.stonewright.bake()=={'FINISHED'}
assert len(bpy.context.object.modifiers)==0
assert bpy.ops.stonewright.preset(preset='STRUCTURE')=={'FINISHED'}
assert bpy.context.object.stonewright.distribution=='SPACED'
print("SCATTER TESTS PASSED")
