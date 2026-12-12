import sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent / "tests"))
import load_addon
import bpy,bmesh,lp_cracks_toolkit as sw
from mathutils import Vector
from lp_cracks_toolkit.surface import SurfaceWalker
sw.register()
obj=bpy.context.object
s=obj.stonewright
s.boolean_solver="EXACT"
s.validation_mode="REPAIR"
s.unique_seed=False
s.cracks=1
s.corner_chips=s.edge_chips=s.pits=0
s.size_mode='ABSOLUTE'
s.length_units=3.5
s.length_variation=0
s.width_units=.1
s.depth_units=.14
s.branch_iterations=2
s.path_mode='WRAP'
# Verify hinge direction and distances independently.
bm=bmesh.new();bm.from_mesh(obj.data);bm.normal_update()
walker=SurfaceWalker(bm)
f=next(f for f in bm.faces if f.normal.z>.9)
root=walker.root(f,Vector((0,0,1)),Vector((1,0,0)))
path,end,h,corners,left=walker.walk(root,root[2],2.5,math.radians(135),8)
print("walk",[(tuple(a),tuple(b),tuple(n)) for a,b,n in path],corners,left,flush=True)
assert corners==1 and left<1e-5
assert (end[1]-Vector((1,0,-.5))).length<1e-4
assert h.dot(Vector((0,0,-1)))>.999
assert walker.walk(root,root[2],2.5,math.radians(45),8)[4]>1
bm.free()

def metrics(o):
    bpy.context.view_layer.update()
    bm=bmesh.new();bm.from_mesh(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    m=(len(bm.faces),bm.calc_volume(signed=False),sum(not e.is_manifold for e in bm.edges))
    bm.free();return m
bad=[]
for kind in ['STRESS','LIGHTNING','Y','RANDOM']:
    s.crack_type=kind
    for seed in range(15):
        s.seed=seed
        assert bpy.ops.stonewright.generate()=={'FINISHED'}
        m=metrics(obj)
        print(kind,seed,m,flush=True)
        if not (m[0]>6 and 0<m[1]<8 and m[2]==0):
            bad.append((kind,seed,m))
        bpy.ops.stonewright.clear()
print("FAILURES",bad,flush=True)
assert not bad
print("WRAP TESTS PASSED")
