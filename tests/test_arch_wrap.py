import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent / "tests"))
import load_addon
import bpy,bmesh,lp_cracks_toolkit as sw
from lp_cracks_toolkit.surface import SurfaceWalker
from mathutils import Vector
sw.register()
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def step_object(name):
    outline=[(-2,0),(2,0),(2,1),(0,1),(0,2.5),(-2,2.5)]
    vs=[(x,y,z) for y in (-1,1) for x,z in outline]
    n=len(outline)
    fs=[tuple(range(n)),tuple(range(n,2*n))]
    for j in range(n):fs.append((j,(j+1)%n,(j+1)%n+n,j+n))
    mesh=sw.oriented_mesh(name,vs,fs)
    o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active=o;o.select_set(True)
    return o
o=step_object("Stair solid")
bm=bmesh.new();bm.from_mesh(o.data);bm.normal_update()
walker=SurfaceWalker(bm)
f=next(f for f in bm.faces if f.normal.z>.9 and f.calc_center_median().z>2)
root=walker.root(f,Vector((-1,0,2.5)),Vector((1,0,0)))
path,end,h,corners,left=walker.walk(root,root[2],3.5,math.radians(135),8)
print("stair walk",[(tuple(a),tuple(b),tuple(n)) for a,b,n in path],corners,left,flush=True)
assert corners==2 and left<1e-5
assert (end[1]-Vector((1,0,1))).length<1e-4
assert h.dot(Vector((1,0,0)))>.999
bm.free()
s=o.stonewright;s.boolean_solver="EXACT";s.validation_mode="REPAIR";s.unique_seed=False;s.path_mode='WRAP';s.cracks=4
s.corner_chips=s.edge_chips=s.pits=0
s.distribution='SPACED';s.scatter_spacing=.6;s.size_mode='ABSOLUTE';s.length_units=3.0;s.width_units=.085;s.depth_units=.1;s.length_variation=.15;s.branch_iterations=2
s.surface_filter='ALL'
def metrics(o):
    bpy.context.view_layer.update()
    bm=bmesh.new();bm.from_mesh(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    m=(len(bm.faces),bm.calc_volume(signed=False),sum(not e.is_manifold for e in bm.edges))
    bm.free();return m
base=metrics(o)
for kind in ['STRESS','LIGHTNING','Y','RANDOM']:
    s.crack_type=kind
    for seed in range(5):
        s.seed=seed
        assert bpy.ops.stonewright.generate()=={'FINISHED'}
        m=metrics(o)
        print(kind,seed,m,flush=True)
        assert m[0]>base[0] and 0<m[1]<base[1] and m[2]==0,(kind,seed,m)
        if kind=='RANDOM' and seed==0:
            assert bpy.ops.stonewright.generate()=={'FINISHED'}
            assert metrics(o)==m
            assert bpy.ops.stonewright.bake()=={'FINISHED'}
            baked=bpy.context.object
            assert metrics(baked)==m
            bpy.data.objects.remove(baked,do_unlink=True)
            bpy.context.view_layer.objects.active=o;o.select_set(True)
        bpy.ops.stonewright.clear()
print("ARCHITECTURE WRAP TESTS PASSED")
