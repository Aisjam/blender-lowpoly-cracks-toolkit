import sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent / "tests"))
import load_addon
import bpy, bmesh, lp_cracks_toolkit as sw
sw.register()

def metrics(obj):
    bpy.context.view_layer.update()
    bm=bmesh.new()
    bm.from_mesh(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    out=len(bm.faces), bm.calc_volume(signed=False), sum(not e.is_manifold for e in bm.edges)
    bm.free()
    return out

obj=bpy.context.object
s=obj.stonewright;s.boolean_solver="EXACT";s.validation_mode="REPAIR";s.path_mode="PLANAR"
s.unique_seed=False
s.cracks=1
s.corner_chips=0
s.edge_chips=0
s.pits=0
s.crack_type='Y'
s.crack_width=.06
s.crack_depth=.09
for iterations in range(5):
    s.branch_iterations=iterations
    for seed in range(5):
        s.seed=seed
        plan=sw.plan_damage(obj,s)
        assert len(plan)==2**(iterations+1)-1
        assert bpy.ops.stonewright.generate()=={'FINISHED'}
        a=metrics(obj)
        print("Y",iterations,seed,a,flush=True)
        assert a[0]>6 and 0<a[1]<8 and a[2]==0,(iterations,seed,a)
        if seed==0:
            assert bpy.ops.stonewright.generate()=={'FINISHED'}
            assert metrics(obj)==a
            assert bpy.ops.stonewright.bake()=={'FINISHED'}
            baked=bpy.context.object
            assert metrics(baked)==a
            bpy.data.objects.remove(baked,do_unlink=True)
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
        assert bpy.ops.stonewright.clear()=={'FINISHED'}
        assert len(sw.owned_cutters(obj))==0
for mode in ['STRESS','LIGHTNING','RANDOM']:
    s.crack_type=mode
    s.cracks=4
    s.branch_iterations=2
    for seed in range(3):
        s.seed=seed
        assert bpy.ops.stonewright.generate()=={'FINISHED'}
        a=metrics(obj)
        print(mode,seed,a,flush=True)
        assert a[0]>6 and 0<a[1]<8 and a[2]==0
        bpy.ops.stonewright.clear()
print("BRANCH TESTS PASSED")
