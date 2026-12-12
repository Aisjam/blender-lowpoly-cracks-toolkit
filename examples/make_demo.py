import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent / "tests"))
import load_addon
import bpy,bmesh,lp_cracks_toolkit as sw
from mathutils import Vector
sw.register()
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
def mat(n,c):
    m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);return m
stone=mat("Warm limestone",(.64,.53,.39))
cut=mat("Fracture interior",(.28,.20,.13))
label=mat("Labels",(.92,.92,.86))
ground=mat("Backdrop",(.21,.24,.27))
def block(name,loc,dims):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o=bpy.context.object;o.name=name;o.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return o
def text(name,loc,size=.24):
    bpy.ops.object.text_add(location=loc,rotation=(math.pi/2,0,0))
    o=bpy.context.object;o.name="Label | "+name;o.data.body=name;o.data.align_x='CENTER';o.data.size=size;o.data.materials.append(label)
def settings(o,kind,seed,length):
    o.data.materials.append(stone);o.data.materials.append(cut)
    s=o.stonewright;s.unique_seed=False;s.seed=seed
    s.corner_chips=s.edge_chips=s.pits=0;s.cut_material=2;s.cracks=1
    s.path_mode='WRAP';s.size_mode='ABSOLUTE';s.crack_type=kind;s.length_units=length
    s.width_units=.14;s.depth_units=.16;s.length_variation=0
    s.surface_filter='TOP';s.direction_angle=-math.pi/2;s.direction_variation=.05
    s.jaggedness=.75;s.segments=7;s.branch_iterations=2
    s.branch_length_falloff=.7;s.branch_thickness_falloff=.77
    return s
for i,(name,kind,seed) in enumerate([("STRESS","STRESS",4),("LIGHTNING","LIGHTNING",5),("Y FRACTURE","Y",8)]):
    x=(i-1)*3.1
    o=block(name,(x,-.55,5.5),(2.5,2.5,2.5))
    s=settings(o,kind,seed,4.7)
    if kind=='Y':
        s.direction_angle=math.pi/2;s.direction_variation=.12;s.branch_angle=math.radians(27)
        s.length_units=5.8
    assert bpy.ops.stonewright.generate()=={'FINISHED'}
    text(name,(x,-2.0,3.83),.29)
# Connected stepped block; the fracture can cross both convex and concave edges.
outline=[(-4.4,0),(4.4,0),(4.4,1.0),(1.2,1.0),(1.2,2.05),(-1.7,2.05),(-1.7,1.30),(-4.4,1.30)]
vs=[(x,y,z) for y in (-1.05,1.05) for x,z in outline]
n=len(outline);fs=[tuple(range(n)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
mesh=sw.oriented_mesh("Steps",vs,fs)
o=bpy.data.objects.new("Connected Architecture",mesh);bpy.context.collection.objects.link(o)
for ob in bpy.context.selected_objects:ob.select_set(False)
o.select_set(True);bpy.context.view_layer.objects.active=o
s=settings(o,'RANDOM',8,3.4)
s.distribution='SPACED';s.cracks=8;s.scatter_spacing=.85;s.surface_filter='TOP'
s.direction_angle=-math.pi/2;s.direction_variation=.60;s.length_variation=.22;s.branch_iterations=1;s.width_units=.10;s.depth_units=.13
assert bpy.ops.stonewright.generate()=={'FINISHED'}
text("CONNECTED STRUCTURE  /  WRAPPED RANDOM SCATTER",(0,-1.31,-.50),.23)
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.95))
bpy.context.object.name="Ground";bpy.context.object.data.materials.append(ground)
bpy.ops.object.camera_add(location=(2.3,-17,12))
cam=bpy.context.object
cam.rotation_euler=(Vector((0,0,3.35))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO';cam.data.ortho_scale=12.0
scene=bpy.context.scene;scene.camera=cam;scene.render.engine='BLENDER_WORKBENCH';scene.render.resolution_x=1400;scene.render.resolution_y=1050;scene.render.resolution_percentage=100
sh=scene.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.show_shadows=False;sh.show_cavity=True;sh.cavity_type='BOTH';sh.curvature_ridge_factor=1.1;sh.curvature_valley_factor=1.2;sh.cavity_ridge_factor=1.2;sh.cavity_valley_factor=1.5;sh.show_specular_highlight=False
bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.shading.color_type='MATERIAL'
            area.spaces.active.overlay.show_overlays=False
scene.render.filepath=str(Path(__file__).resolve().parent / "LP_Cracks_Toolkit_0.3.0_Preview.png")
bpy.ops.wm.save_as_mainfile(filepath=str(Path(__file__).resolve().parent / "LP_Cracks_Toolkit_0.3.0_Demo.blend"))
bpy.ops.render.render(write_still=True)
