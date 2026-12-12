import sys, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
import load_addon
import bpy, bmesh, lp_cracks_toolkit as sw
sw.register()

def metrics(obj):
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    bm.normal_update()
    out = len(bm.faces), bm.calc_volume(signed=False), sum(not e.is_manifold for e in bm.edges)
    bm.free()
    return out

def seed_signature(obj):
    return [(c.name.split(" | ")[-1].split(".")[0], tuple(tuple(v.co) for v in c.data.vertices)) for c in sw.owned_cutters(obj)]

def cube(name):
    bpy.ops.mesh.primitive_cube_add()
    obj=bpy.context.object
    obj.name=name
    obj.stonewright.boolean_solver="EXACT"
    obj.stonewright.validation_mode="REPAIR"
    return obj

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for preset in sw.PRESETS:
    for seed in range(3):
        obj = cube(f"{preset}_{seed}")
        obj.stonewright.seed = seed
        obj.stonewright.unique_seed = False
        bpy.ops.stonewright.preset(preset=preset)
        assert bpy.ops.stonewright.generate() == {'FINISHED'}
        a=metrics(obj)
        print(preset, seed, a)
        assert a[0] > 6 and 0 < a[1] < 8 and a[2] == 0
        signature = seed_signature(obj)
        assert bpy.ops.stonewright.generate() == {'FINISHED'}
        assert seed_signature(obj) == signature
        assert metrics(obj) == a
        assert len(sw.damage_mods(obj)) == len(sw.owned_cutters(obj))
        assert bpy.ops.stonewright.bake() == {'FINISHED'}
        baked=bpy.context.object
        assert len(baked.modifiers) == 0 and metrics(baked) == a
        bpy.data.objects.remove(baked, do_unlink=True)
        bpy.context.view_layer.objects.active=obj
        obj.select_set(True)
        assert bpy.ops.stonewright.clear() == {'FINISHED'} and metrics(obj)[0] == 6 and abs(metrics(obj)[1]-8.0) < 1e-5 and metrics(obj)[2] == 0
        assert not sw.owned_cutters(obj)
        bpy.data.objects.remove(obj, do_unlink=True)

a = cube("Stone A")
b = cube("Stone B")
a.select_set(True)
assert bpy.ops.stonewright.generate(batch=True) == {'FINISHED'}
assert metrics(a)[1] < 8 and metrics(b)[1] < 8
assert seed_signature(a) != seed_signature(b)
# Duplicate the object without its child cutters, then clear duplicate without affecting original.
d = b.copy()
d.data = b.data.copy()
bpy.context.collection.objects.link(d)
sw.clear_damage(d)
assert metrics(b)[1] < 8
assert abs(metrics(d)[1]-8) < 1e-5
print("ALL TESTS PASSED")
