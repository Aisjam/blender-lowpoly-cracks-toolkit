bl_info = {
    "name": "LP Cracks Toolkit",
    "author": "Aisjam",
    "version": (0, 3, 3),
    "blender": (4, 2, 0),
    "location": "3D View > Sidebar > LP Cracks Toolkit",
    "description": "Seeded, editable stone cracks, chips and surface damage",
    "category": "Object",
}

import bpy
import bmesh
import hashlib
import math
import random
from collections import Counter
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from bpy.props import BoolProperty, FloatProperty, IntProperty, PointerProperty, EnumProperty
from .surface import SurfaceWalker, wrapped_paths

PREFIX = "SW | "
TAG = "_stonewright_cutter"
SETTINGS = (
    "seed", "unique_seed", "cracks", "crack_type", "branch_iterations", "branch_angle",
    "branch_length_falloff", "branch_thickness_falloff", "branch_probability",
    "branch_angle_variation", "tip_taper", "distribution", "count_mode", "scatter_density",
    "scatter_spacing", "surface_filter", "size_mode", "length_units", "width_units",
    "depth_units", "length_variation", "direction_angle", "direction_variation",
    "crack_length", "crack_width", "crack_depth",
    "path_mode", "wrap_max_angle", "wrap_max_crossings",
    "jaggedness", "segments", "corner_chips", "edge_chips", "chip_size",
    "chip_depth", "pits", "pit_size", "sharp_angle", "cut_material", "preserve_source_faults", "boolean_solver", "validation_mode",
)
PRESETS = {
    "LIGHT": (1, .65, .025, .035, .35, 5, 2, 2, .075, .65, 0, .09),
    "WEATHERED": (2, .85, .04, .065, .65, 6, 3, 4, .12, .75, 1, .12),
    "RUINED": (3, 1.1, .065, .12, .85, 7, 5, 6, .20, .9, 2, .18),
}
PRESET_KEYS = ("cracks", "crack_length", "crack_width", "crack_depth",
               "jaggedness", "segments", "corner_chips", "edge_chips",
               "chip_size", "chip_depth", "pits", "pit_size")


class STONEWRIGHT_Settings(bpy.types.PropertyGroup):
    seed: IntProperty(name="Seed", default=0, min=0, max=2147483647)
    unique_seed: BoolProperty(name="Vary by Object", default=True,
                             description="Combine the seed with the object name")
    cracks: IntProperty(name="Count", default=2, min=0, max=64)
    distribution: EnumProperty(name="Placement", items=[
        ('FACE', "Face Based", "Choose large faces; one per face until the pool is exhausted"),
        ('SPACED', "Spaced Surface", "Area-weighted random surface sampling with minimum 3D spacing"),
    ], default='FACE')
    count_mode: EnumProperty(name="Count Mode", items=[
        ('COUNT', "Fixed Count", "Request a fixed number of crack roots"),
        ('DENSITY', "Surface Density", "Request cracks per square Blender unit of eligible surface"),
    ], default='COUNT')
    scatter_density: FloatProperty(name="Density", default=.35, min=0, max=100,
                                   soft_max=5, precision=2,
                                   description="Crack roots per square local Blender unit, capped at 64")
    scatter_spacing: FloatProperty(name="Minimum Spacing", default=.8, min=0, max=10000,
                                   soft_max=10, subtype='DISTANCE', unit='LENGTH',
                                   description="Minimum 3D distance between crack roots on this object")
    surface_filter: EnumProperty(name="Surface Filter", items=[
        ('ALL', "All Surfaces", "All eligible faces"),
        ('WALLS', "Walls", "Normals within 30 degrees of horizontal"),
        ('TOP', "Upward Faces", "Normals pointing mostly upward"),
        ('BOTTOM', "Downward Faces", "Normals pointing mostly downward"),
    ], default='ALL')
    size_mode: EnumProperty(name="Crack Dimensions", items=[
        ('RELATIVE', "Relative to Mesh", "Length follows face size; width and depth follow shortest mesh dimension"),
        ('ABSOLUTE', "Absolute Units", "Fixed dimensions in local Blender units; apply scale first"),
    ], default='RELATIVE')
    length_units: FloatProperty(name="Length", default=1.0, min=.001, max=10000,
                                soft_max=10, subtype='DISTANCE', unit='LENGTH')
    width_units: FloatProperty(name="Width", default=.06, min=.0001, max=1000,
                               soft_max=.5, subtype='DISTANCE', unit='LENGTH')
    depth_units: FloatProperty(name="Depth", default=.08, min=.0001, max=1000,
                               soft_max=.5, subtype='DISTANCE', unit='LENGTH')
    length_variation: FloatProperty(name="Length Variation", default=.15, min=0, max=.95, subtype='FACTOR')
    direction_angle: FloatProperty(name="Direction", default=0, min=-math.pi, max=math.pi, subtype='ANGLE')
    direction_variation: FloatProperty(name="Direction Randomness", default=1, min=0, max=1,
                                       subtype='FACTOR', description="0 follows Direction; 1 allows all angles")
    tip_taper: FloatProperty(name="Tip Thickness", default=.08, min=.02, max=1, subtype='FACTOR',
                             description="Low values create thin pointed ends; 1 leaves blunt cuts")
    branch_probability: FloatProperty(name="Split Probability", default=1, min=0, max=1,
                                      subtype='FACTOR', description="Chance of each possible recursive split")
    branch_angle_variation: FloatProperty(name="Angle Variation", default=.16, min=0, max=.9,
                                         subtype='FACTOR', description="Random variation in the branch angle")
    crack_type: EnumProperty(name="Crack Type", items=[
        ('STRESS', "Stress", "Single irregular fracture"),
        ('Y', "Y Fracture", "Recursive binary branching fracture"),
        ('LIGHTNING', "Lightning", "Sharp alternating zigzag fracture"),
        ('RANDOM', "Random", "Seeded mix of stress, Y and lightning fractures"),
    ], default='STRESS')
    path_mode: EnumProperty(name="Path Mode", items=[
        ('WRAP', "Wrap Across Surfaces", "Walk along connected faces and continue over edges"),
        ('PLANAR', "Single Plane", "Original straight face-plane projection"),
    ], default='PLANAR')
    wrap_max_angle: FloatProperty(name="Max Corner Angle", default=math.radians(135),
                                  min=math.radians(1), max=math.radians(179), subtype='ANGLE',
                                  description="Stop if a face transition exceeds this angle")
    wrap_max_crossings: IntProperty(name="Corner Crossings", default=8, min=0, max=32,
                                    description="Maximum changes of face normal per trace direction or Y branch; coplanar diagonals do not count")
    branch_iterations: IntProperty(name="Branch Iterations", default=2, min=0, max=4,
                                   description="Number of recursive splits; 0 = trunk only, 1 = Y, 2 = both tips split again")
    branch_angle: FloatProperty(name="Branch Angle", default=math.radians(34),
                                min=math.radians(10), max=math.radians(70), subtype='ANGLE',
                                description="Half-angle of each split relative to the incoming branch")
    branch_length_falloff: FloatProperty(name="Length Falloff", default=.65, min=.3, max=.85,
                                          subtype='FACTOR', description="Length multiplier per iteration")
    branch_thickness_falloff: FloatProperty(name="Thickness Falloff", default=.65, min=.35, max=.9,
                                             subtype='FACTOR', description="Width and depth multiplier per iteration")
    crack_length: FloatProperty(name="Length (face ratio)", default=.85, min=.1, max=2.0)
    crack_width: FloatProperty(name="Width (size ratio)", default=.04, min=.002, max=.3, precision=3)
    crack_depth: FloatProperty(name="Depth (size ratio)", default=.065, min=.002, max=.5, precision=3)
    jaggedness: FloatProperty(name="Jaggedness", default=.65, min=0, max=1, subtype='FACTOR')
    segments: IntProperty(name="Segments", default=6, min=2, max=16)
    corner_chips: IntProperty(name="Corner Chips", default=3, min=0, max=12)
    edge_chips: IntProperty(name="Edge Chips", default=4, min=0, max=16)
    chip_size: FloatProperty(name="Size (ratio)", default=.12, min=.01, max=.45)
    chip_depth: FloatProperty(name="Depth Factor", default=.75, min=.1, max=2.0)
    pits: IntProperty(name="Count", default=1, min=0, max=8)
    pit_size: FloatProperty(name="Size (ratio)", default=.12, min=.01, max=.4)
    sharp_angle: FloatProperty(name="Sharp Edge Angle", default=math.radians(25),
                               min=math.radians(1), max=math.radians(179), subtype='ANGLE')
    cut_material: IntProperty(name="Cut Material Slot", default=0, min=0, max=32767,
                              description="Zero = first material; otherwise use the indicated 1-based existing material slot")
    preserve_source_faults: BoolProperty(
        name="Preserve Existing Openings", default=True,
        description="Allow existing open edges in the source. In Repair mode retain them only when the damage adds no new faults")
    boolean_solver: EnumProperty(
        name="Boolean Solver", default='FLOAT',
        items=[
            ('FLOAT', "Float / Fast", "Fast floating-point Boolean; called Fast in older Blender versions"),
            ('EXACT', "Exact", "Robust general-purpose solver, slower on large stacks"),
            ('MANIFOLD', "Manifold", "Fast solver for manifold solids, when available in the installed Blender version"),
        ])
    validation_mode: EnumProperty(
        name="Validation", default='OFF',
        items=[
            ('OFF', "Off (Fast)", "Generate all planned cutters without inspecting or retrying each Boolean"),
            ('REPORT', "Report Only", "Check the final result once and report problems without dropping cuts"),
            ('REPAIR', "Repair (Slow)", "Validate cutter meshes, retry failed cuts and skip cuts that introduce new faults"),
        ])



def valid_target(obj):
    return obj is not None and obj.type == 'MESH' and not obj.get(TAG) and not obj.library


def damage_mods(obj):
    return [m for m in obj.modifiers if m.type == 'BOOLEAN' and m.name.startswith(PREFIX)]


def owned_cutters(obj):
    return [child for child in obj.children if child.get(TAG)]


def remove_cutter(cutter):
    mesh = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if mesh and mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def clear_damage(obj):
    for m in damage_mods(obj):
        obj.modifiers.remove(m)
    for cutter in owned_cutters(obj):
        # Duplicated sources may still reference a cutter owned by another object.
        if not any(m.type == 'BOOLEAN' and m.object == cutter
                   for other in bpy.data.objects for m in other.modifiers):
            remove_cutter(cutter)


def rng_for(obj, s):
    salt = int.from_bytes(hashlib.blake2b(obj.name.encode(), digest_size=8).digest(), 'little') if s.unique_seed else 0
    return random.Random(s.seed ^ salt)


def basis(normal):
    n = normal.normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < .9 else Vector((0, 1, 0))
    u = ref.cross(n).normalized()
    v = n.cross(u).normalized()
    return u, v


def oriented_mesh(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
    finally:
        bm.free()
    mesh.update()
    return mesh


def crack_geometry(center, normal, direction, length, width, depth, s, rng):
    """Closed triangular-section wedge. Longitudinal stations are monotonic."""
    u = direction.normalized()
    v = normal.cross(u).normalized()
    count = s.segments + 1
    verts = []
    above = max(width, depth * .35)
    for i in range(count):
        t = i / (count - 1)
        x = (t - .5) * length
        y = rng.uniform(-1, 1) * s.jaggedness * min(length * .09, length / count * .7)
        taper = s.tip_taper if i in (0, count - 1) else rng.uniform(.65, 1.2)
        # The centre penetrates the face; endpoints taper to shallow narrow marks.
        w = width * taper * .5
        d = depth * taper
        p = center + x*u + y*v
        verts.extend((p - w*v + above*normal, p + w*v + above*normal, p - d*normal))
    faces = [(0, 2, 1)]
    for i in range(count - 1):
        a, b = 3*i, 3*(i+1)
        for j in range(3):
            k = (j+1) % 3
            # Triangulate the side surfaces: successive cross sections may twist.
            faces.extend(((a+j, a+k, b+k), (a+j, b+k, b+j)))
    end = 3*(count-1)
    faces.append((end, end+1, end+2))
    return verts, faces


def path_wedge(start, end, normal, width, depth, segments, jaggedness, rng,
               start_taper=.08, end_taper=.08, lightning=False):
    """Closed V-section cutter with exact, non-jittered junctions."""
    direction = end - start
    length = direction.length
    u = direction.normalized()
    v = normal.cross(u).normalized()
    width = min(width, length * .28)
    above = max(width, depth * .35)
    verts = []
    polarity = rng.choice((-1, 1))
    amplitude = min(length * (.20 if lightning else .09),
                    length / segments * (1.6 if lightning else .65)) * jaggedness
    for i in range(segments + 1):
        t = i / segments
        if i == 0:
            taper, offset = start_taper, 0
        elif i == segments:
            taper, offset = end_taper, 0
        else:
            taper = rng.uniform(.75, 1.08)
            if lightning:
                offset = polarity * (-1)**i * rng.uniform(.65, 1.0) * amplitude
            else:
                offset = rng.uniform(-amplitude, amplitude)
        p = start.lerp(end, t) + offset*v
        w = width*taper*.5
        d = depth*taper
        verts.extend((p - w*v + above*normal, p + w*v + above*normal, p - d*normal))
    faces = [(0, 2, 1)]
    for i in range(segments):
        a, b = 3*i, 3*(i+1)
        for j in range(3):
            k = (j+1) % 3
            faces.extend(((a+j, a+k, b+k), (a+j, b+k, b+j)))
    end_idx = 3*segments
    faces.append((end_idx, end_idx+1, end_idx+2))
    return verts, faces


def branching_geometry(center, normal, direction, length, width, depth, s, rng):
    """Recursive binary tree of overlapping closed V-wedges.

    Each junction overlaps within the solid instead of merely touching at an edge.
    A separate Exact Boolean per path avoids self-intersecting cutter meshes.
    """
    iterations = s.branch_iterations
    decay = s.branch_length_falloff
    thickness = s.branch_thickness_falloff
    trunk_length = length / sum(decay**i for i in range(iterations + 1))
    start = center - direction * (length * .47)
    result = []

    def grow(p, heading, level, path_length, w, d):
        tip = p + heading*path_length
        splits = level < iterations and (s.branch_probability >= 1 or rng.random() < s.branch_probability)
        # Branch cutters extend back into their parent cut to join solidly.
        overlap = min(w*1.05, path_length*.20)
        a = p - heading*overlap if level else p
        b = tip + heading*overlap*.6 if splits else tip
        segments = max(2, round(s.segments*(.74**level)))
        result.append(("Y Trunk" if level == 0 else f"Y Branch {level}",
                       path_wedge(a, b, normal, w, d, segments, s.jaggedness,
                                  rng, .90 if level else s.tip_taper, .95 if splits else s.tip_taper)))
        if splits:
            side = normal.cross(heading).normalized()
            for sign in (-1, 1):
                angle = min(math.radians(85), s.branch_angle * rng.uniform(1-s.branch_angle_variation, 1+s.branch_angle_variation)) * sign
                child = (math.cos(angle)*heading + math.sin(angle)*side).normalized()
                grow(tip, child, level+1, path_length*decay*rng.uniform(.87, 1.08),
                     w*thickness, d*thickness)

    grow(start, direction, 0, trunk_length, width, depth)
    return result


def chip_geometry(center, normal, radius, depth_factor, rng, kind):
    """Faceted convex-ish cutter: distorted icosahedron with a local surface basis."""
    bm = bmesh.new()
    try:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        bm.verts.index_update()
        u, v = basis(normal)
        angle = rng.uniform(0, math.tau)
        a = math.cos(angle)*u + math.sin(angle)*v
        b = normal.cross(a).normalized()
        sx = radius*rng.uniform(.85, 1.25)
        sy = radius*rng.uniform(.5, .95)
        sz = radius*depth_factor
        if kind == "Edge":
            sx *= 1.25
        if kind == "Pit":
            sz *= .55
        # Centre on/outside the surface to remove a shallow angular fragment.
        origin = center + normal * sz * (.35 if kind == "Pit" else .15)
        verts = []
        for vert in bm.verts:
            p = vert.co
            k = rng.uniform(.85, 1.12)
            verts.append(origin + k*(a*p.x*sx + b*p.y*sy + normal*p.z*sz))
        faces = [tuple(v.index for v in f.verts) for f in bm.faces]
        return verts, faces
    finally:
        bm.free()


class InvalidCutter(ValueError):
    """Generated cutter could not form a closed, non-zero-volume solid."""


def mesh_issue_count(mesh, *, check_vertices=True):
    """Detect open/non-manifold edges, inconsistent winding and empty volumes.

    Cutter volumes also require manifold vertices. On a Boolean target we
    allow point-only contacts between otherwise closed surfaces: they don't
    create open faces and rejecting them can discard an otherwise valid cut.
    """
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        if not bm.faces:
            return 1
        bm.normal_update()
        return (sum(not e.is_manifold or not e.is_contiguous for e in bm.edges)
                + (sum(not v.is_manifold for v in bm.verts) if check_vertices else 0)
                + int(bm.calc_volume(signed=False) <= 0))
    finally:
        bm.free()


def mesh_faults(mesh, tolerance=None):
    """Return persistent edge fault signatures, rather than just a count.

    Exact Boolean can reuse a source edge with different vertex indices.
    Compare local positions and fault type so a new hole cannot be hidden
    by the simultaneous disappearance of an older fault.
    """
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.normal_update()
        if tolerance is None:
            if bm.verts:
                extent = max(max(v.co[i] for v in bm.verts)-min(v.co[i] for v in bm.verts)
                             for i in range(3))
            else:
                extent = 0
            tolerance = max(1e-7, extent*1e-6)
        faults = Counter()
        for edge in bm.edges:
            if edge.is_manifold and edge.is_contiguous:
                continue
            positions = tuple(sorted(tuple(round(c/tolerance) for c in v.co) for v in edge.verts))
            fault = len(edge.link_faces) if not edge.is_manifold else "winding"
            faults[(fault, positions)] += 1
        volume = bm.calc_volume(signed=False) if bm.faces else 0
        return faults, tolerance, bool(bm.faces) and volume > 0
    finally:
        bm.free()


def new_mesh_faults(mesh, baseline, tolerance):
    faults, _, has_volume = mesh_faults(mesh, tolerance)
    return not has_volume or bool(faults - baseline)


def base_mesh_without_damage(obj, context):
    """Take an independent evaluated mesh snapshot, preserving modifier states."""
    visibility = [(m, m.show_viewport) for m in damage_mods(obj)]
    try:
        for m, _ in visibility:
            m.show_viewport = False
        context.view_layer.update()
        depsgraph = context.evaluated_depsgraph_get()
        return bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph),
                                              preserve_all_data_layers=True, depsgraph=depsgraph)
    finally:
        for m, visible in visibility:
            m.show_viewport = visible
        context.view_layer.update()


def triangle_self_intersections(geometry):
    """Non-adjacent triangle contacts are conservatively treated as folds."""
    verts, faces = geometry
    if not faces:
        return True
    triangles = [tuple(f) for f in faces]
    if any(len(f) != 3 for f in triangles):
        return False
    tree = BVHTree.FromPolygons(verts, triangles, all_triangles=True)
    return any(a < b and set(triangles[a]).isdisjoint(triangles[b])
               for a, b in tree.overlap(tree))


def convex_section(points):
    """Make a closed, outward-facing convex solid from a local sweep span."""
    bm = bmesh.new()
    try:
        for point in points:
            bm.verts.new(point)
        hull = bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
        unused = {item for item in hull['geom_unused'] + hull['geom_interior']
                  if isinstance(item, bmesh.types.BMVert) and item.is_valid}
        if unused:
            bmesh.ops.delete(bm, geom=list(unused), context='VERTS')
        if len(bm.faces) < 4 or any(not e.is_manifold for e in bm.edges):
            return None
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if bm.calc_volume(signed=True) <= 0:
            return None
        bm.verts.index_update()
        return ([v.co.copy() for v in bm.verts],
                [tuple(v.index for v in face.verts) for face in bm.faces])
    finally:
        bm.free()


def union_sections(parts, context):
    """Fuse overlapping convex sections using Blender's Exact solid union.

    An empty collection operand with Self Intersection enabled resolves
    overlapping closed islands within the mesh itself. Keep the result only
    when it is a closed manifold; otherwise fall back to independent solids.
    """
    verts, faces = [], []
    for _, (points, polygons) in parts:
        offset = len(verts)
        verts.extend(points)
        faces.extend(tuple(offset+i for i in f) for f in polygons)
    mesh = oriented_mesh("LP Cracks temporary union", verts, faces)
    temp = bpy.data.objects.new("LP Cracks temporary union", mesh)
    empty = bpy.data.collections.new("LP Cracks temporary operand")
    evaluated = None
    try:
        context.collection.objects.link(temp)
        context.scene.collection.children.link(empty)
        mod = temp.modifiers.new("Union closed sections", 'BOOLEAN')
        mod.operation = 'UNION'
        mod.solver = 'EXACT'
        mod.operand_type = 'COLLECTION'
        mod.collection = empty
        mod.use_self = True
        context.view_layer.update()
        dg = context.evaluated_depsgraph_get()
        evaluated = bpy.data.meshes.new_from_object(temp.evaluated_get(dg), depsgraph=dg)
        if mesh_issue_count(evaluated):
            return None
        return ([v.co.copy() for v in evaluated.vertices],
                [tuple(f.vertices) for f in evaluated.polygons])
    finally:
        bpy.data.objects.remove(temp, do_unlink=True)
        bpy.data.collections.remove(empty)
        bpy.data.meshes.remove(mesh)
        if evaluated is not None:
            bpy.data.meshes.remove(evaluated)


def solid_parts(kind, geometry, context):
    """Keep a clean sweep intact; repair persistent folds as convex spans.

    Adjacent spans overlap so no sliver of the original mesh remains at
    their joins. Union them into a single closed volume when possible,
    or retain separate validated solids as a fallback.
    """
    verts, faces = geometry
    if not kind.startswith('Wrapped') or not triangle_self_intersections(geometry):
        return [(kind, geometry)]
    rings = [verts[i:i+3] for i in range(0, len(verts), 3)]
    result = []
    for i in range(len(rings)-1):
        points = list(rings[i]) + list(rings[i+1])
        if i:
            points += [a.lerp(b, .12) for a, b in zip(rings[i], rings[i-1])]
        if i+2 < len(rings):
            points += [a.lerp(b, .12) for a, b in zip(rings[i+1], rings[i+2])]
        part = convex_section(points)
        if part is not None:
            result.append((f"{kind} Segment", part))
    if len(result) > 1:
        union = union_sections(result, context)
        if union is not None:
            return [(kind + " Solid", union)]
    return result


def available_solvers():
    """Read the host Blender's actual Boolean solver identifiers."""
    return {item.identifier for item in bpy.types.BooleanModifier.bl_rna.properties['solver'].enum_items}


def resolve_solver(requested):
    available = available_solvers()
    fast = 'FLOAT' if 'FLOAT' in available else 'FAST' if 'FAST' in available else 'EXACT'
    if requested == 'FLOAT':
        return fast
    if requested in available:
        return requested
    return fast


def configure_solver(mod, solver, kind):
    mod.solver = solver
    if solver == 'EXACT' and kind.startswith('Wrapped'):
        mod.use_self = True


def add_cutter(obj, kind, geometry, material_index, context, *, solver='EXACT', validate=True):
    mesh = oriented_mesh("SW " + kind, *geometry)
    if validate and mesh_issue_count(mesh):
        bpy.data.meshes.remove(mesh)
        raise InvalidCutter(f"{kind} did not form a closed volume")
    cutter = bpy.data.objects.new("SW " + obj.name + " | " + kind, mesh)
    try:
        collection = obj.users_collection[0] if obj.users_collection else context.collection
        collection.objects.link(cutter)
        cutter[TAG] = True
        cutter.parent = obj
        cutter.matrix_parent_inverse = Matrix.Identity(4)
        cutter.matrix_basis = Matrix.Identity(4)
        cutter.display_type = 'WIRE'
        cutter.hide_render = True
        if hasattr(cutter, "visible_camera"):
            cutter.visible_camera = False
        for mat in obj.data.materials:
            mesh.materials.append(mat)
        if len(mesh.materials):
            for face in mesh.polygons:
                face.material_index = material_index
        mod = obj.modifiers.new(PREFIX + kind, 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        configure_solver(mod, solver, kind)
        mod.object = cutter
        if hasattr(mod, 'material_mode'):
            mod.material_mode = 'INDEX'
        cutter.hide_set(True, view_layer=context.view_layer)
        return cutter
    except Exception:
        for mod in damage_mods(obj):
            if mod.object == cutter:
                obj.modifiers.remove(mod)
        remove_cutter(cutter)
        raise


def face_allowed(face, s):
    z = face.normal.z
    return (s.surface_filter == 'ALL' or
            s.surface_filter == 'WALLS' and abs(z) <= .5 or
            s.surface_filter == 'TOP' and z > .5 or
            s.surface_filter == 'BOTTOM' and z < -.5)


def scatter_roots(bm, faces, s, rng, stats=None):
    """Area-weighted triangle sampling with spatial hash rejection (3D spacing).

    Supports several cracks on large faces and disconnected closed solids in one mesh.
    """
    allowed = set(faces)
    triangles, weights = [], []
    for loops in bm.calc_loop_triangles():
        f = loops[0].face
        if f not in allowed:
            continue
        a, b, c = (loop.vert.co.copy() for loop in loops)
        area = (b-a).cross(c-a).length*.5
        if area > 1e-12:
            triangles.append((f, a, b, c))
            weights.append(area)
    if not triangles:
        if stats is not None:
            stats["no_surfaces"] = True
        return []
    raw_requested = s.cracks if s.count_mode == 'COUNT' else round(sum(weights)*s.scatter_density)
    requested = max(0, min(64, raw_requested))
    if stats is not None:
        stats["requested"] = raw_requested
        stats["root_cap"] = raw_requested > 64
    if not requested:
        return []
    spacing = s.scatter_spacing
    cells = {}
    placed = []
    cumulative = []
    total = 0
    for weight in weights:
        total += weight
        cumulative.append(total)
    # Bounded attempts so heavy spacing cannot stall the UI.
    for _ in range(max(128, requested*100)):
        f, a, b, c = rng.choices(triangles, cum_weights=cumulative, k=1)[0]
        u = math.sqrt(rng.random())
        v = rng.random()
        p = (1-u)*a + u*(1-v)*b + u*v*c
        if spacing > 1e-8:
            cell = tuple(math.floor(x/spacing) for x in p)
            near = False
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    for dz in (-1,0,1):
                        near = near or any((p-q).length_squared < spacing**2 for q in cells.get(
                            (cell[0]+dx,cell[1]+dy,cell[2]+dz), ()))
            if near:
                continue
            cells.setdefault(cell, []).append(p)
        placed.append((f,p))
        if len(placed) >= requested:
            break
    if stats is not None:
        stats["spacing_limited"] = len(placed) < requested
    return placed


def plan_damage(obj, s, stats=None, *, source_mesh=None, allow_open=False):
    """Generate local-space cutter geometry from the base mesh without editing it."""
    rng = rng_for(obj, s)
    bm = bmesh.new()
    result = []
    try:
        bm.from_mesh(source_mesh if source_mesh is not None else obj.data)
        bm.normal_update()
        if len(bm.faces) == 0:
            raise ValueError("Mesh has no faces")
        faulty_winding = any(not e.is_manifold or not e.is_contiguous for e in bm.edges)
        if faulty_winding and not allow_open:
            raise ValueError("Mesh must be a closed solid. Use Repair Solid Copy or enable Preserve Existing Openings.")
        if faulty_winding and allow_open:
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.normal_update()
        coords = [v.co for v in bm.verts]
        dims = [max(p[i] for p in coords)-min(p[i] for p in coords) for i in range(3)]
        size = min(dims)
        if size < 1e-6:
            raise ValueError("Mesh has zero thickness. Add a Solidify modifier before generating cracks.")
        # Restrict tiny faces (e.g. bevels) from surface damage placement.
        faces = [f for f in bm.faces if f.calc_area() > size*size*.005 and f.normal.length > 0]
        faces = faces or [f for f in bm.faces if f.calc_area() > 1e-12]
        areas = [f.calc_area() for f in faces]
        if not faces:
            raise ValueError("No valid faces")
        sharp = []
        for e in bm.edges:
            if e.is_manifold and e.calc_length() > size*.005 and e.calc_face_angle(0) >= s.sharp_angle:
                sharp.append(e)
        sharp_set = set(sharp)
        corners = [v for v in bm.verts if sum(e in sharp_set for e in v.link_edges) >= 3]
        # Fallback for bevelled meshes: prefer vertices incident to two sharp edges.
        if not corners:
            corners = [v for v in bm.verts if sum(e in sharp_set for e in v.link_edges) >= 2]
        rng.shuffle(corners)
        edge_pool = list(sharp)
        face_pool = list(faces)

        def choose_face():
            nonlocal face_pool
            if not face_pool:
                face_pool = list(faces)
            f = rng.choices(face_pool, weights=[q.calc_area() for q in face_pool], k=1)[0]
            face_pool.remove(f)
            return f

        # Surface placement considers the entire mesh rather than one block at a time.
        crack_faces = [f for f in faces if face_allowed(f, s)]
        if s.distribution == 'SPACED':
            roots = scatter_roots(bm, crack_faces, s, rng, stats)
        else:
            def face_roots():
                pool = list(crack_faces)
                for _ in range(s.cracks if crack_faces else 0):
                    if not pool:
                        pool = list(crack_faces)
                    f = rng.choices(pool, weights=[q.calc_area() for q in pool], k=1)[0]
                    pool.remove(f)
                    center = f.calc_center_median().copy()
                    vertex = rng.choice(list(f.verts)).co
                    yield f, center.lerp(vertex, rng.uniform(.02, .3))
            roots = face_roots()
            if stats is not None:
                stats["requested"] = s.cracks
                stats["no_surfaces"] = not crack_faces
        root_count = 0
        walker = SurfaceWalker(bm) if s.path_mode == 'WRAP' else None
        for f, center in roots:
            n = f.normal.copy().normalized()
            u, v = basis(n)
            theta = s.direction_angle + rng.uniform(-math.pi, math.pi)*s.direction_variation
            direction = math.cos(theta)*u + math.sin(theta)*v
            projections = [(vert.co-center).dot(direction) for vert in f.verts]
            span = max(projections) - min(projections)
            variation = rng.uniform(1-s.length_variation, 1+s.length_variation)
            if s.size_mode == 'ABSOLUTE':
                length = max(.0001, s.length_units*variation)
                width, depth = s.width_units, s.depth_units
            else:
                length = max(size*.04, span*s.crack_length*variation)
                width, depth = size*s.crack_width, size*s.crack_depth
            width = min(width, length*.25)
            kind = s.crack_type
            if kind == 'RANDOM':
                kind = rng.choice(('STRESS', 'Y', 'LIGHTNING'))
            if walker is not None:
                paths = wrapped_paths(walker, f, center, direction, length, width, depth, s, rng, kind)
                if not paths:
                    continue
            elif kind == 'Y':
                paths = branching_geometry(center, n, direction, length, width, depth, s, rng)
            elif kind == 'LIGHTNING':
                paths = [("Lightning", path_wedge(center-direction*length*.5,
                              center+direction*length*.5, n, width, depth,
                              s.segments, s.jaggedness, rng, s.tip_taper, s.tip_taper, lightning=True))]
            else:
                paths = [("Crack", crack_geometry(center, n, direction, length, width,
                              depth, s, rng))]
            if len(result) + len(paths) > 128:
                if stats is not None:
                    stats["path_cap"] = True
                break
            result.extend(paths)
            root_count += 1
        if stats is not None:
            stats["roots"] = root_count
            stats["paths"] = len(result)

        for vert in corners[:s.corner_chips]:
            n = vert.normal.copy()
            if n.length < .001:
                continue
            result.append(("Corner", chip_geometry(vert.co.copy(), n.normalized(),
                          size*s.chip_size*rng.uniform(.7, 1.3), s.chip_depth, rng, "Corner")))

        for _ in range(min(s.edge_chips, len(edge_pool))):
            e = rng.choices(edge_pool, weights=[q.calc_length() for q in edge_pool], k=1)[0]
            edge_pool.remove(e)
            p = e.verts[0].co.lerp(e.verts[1].co, rng.uniform(.2, .8))
            n = sum((f.normal for f in e.link_faces), Vector())
            if n.length < .001:
                continue
            radius = min(size*s.chip_size*rng.uniform(.65, 1.2), e.calc_length()*.45)
            result.append(("Edge", chip_geometry(p, n.normalized(), radius, s.chip_depth, rng, "Edge")))

        for _ in range(s.pits):
            f = choose_face()
            p = f.calc_center_median().lerp(rng.choice(list(f.verts)).co, rng.uniform(.1, .5))
            radius = min(size*s.pit_size*rng.uniform(.7, 1.2), math.sqrt(f.calc_area())*.35)
            result.append(("Pit", chip_geometry(p, f.normal.normalized(), radius, s.chip_depth, rng, "Pit")))
        return result
    finally:
        bm.free()


def generate(obj, settings, context, report=None):
    stats = {}
    geometry = []
    solver = resolve_solver(settings.boolean_solver)
    validation = settings.validation_mode
    strict = validation == 'REPAIR'
    if settings.boolean_solver == 'MANIFOLD' and solver != 'MANIFOLD' and report:
        report({'WARNING'}, f"Manifold is unavailable in this Blender version; using {solver} instead.")
    material_index = min(max(0, settings.cut_material-1), max(0, len(obj.data.materials)-1))
    # Plan before removing the previous result, and stage new modifiers first.
    old_mods = damage_mods(obj)
    old_cutters = owned_cutters(obj)
    new_cutters = []
    geometry_by_cutter = {}
    old_visibility = [(m, m.show_viewport) for m in old_mods]
    try:
        # Evaluate only the new cuts, not both generations at once. Keep the
        # previous live result if an extreme setting empties the entire mesh.
        for m, _ in old_visibility:
            m.show_viewport = False
        # Fast mode does not evaluate the old modifier stack or run mesh-fault
        # checks. Only evaluate a source when another enabled modifier actually
        # changes its geometry (e.g. Solidify).
        has_existing = any(m not in old_mods and m.show_viewport for m in obj.modifiers)
        if has_existing:
            context.view_layer.update()
            source = obj.evaluated_get(context.evaluated_depsgraph_get()).data
        else:
            source = obj.data
        baseline, tolerance = Counter(), None
        if validation != 'OFF':
            baseline, tolerance, has_volume = mesh_faults(source)
            if strict and not has_volume:
                raise ValueError("Source has no usable enclosed volume. Fix face winding or add Solidify to a flat surface; try Repair Solid Copy.")
            if strict and baseline and not settings.preserve_source_faults:
                raise ValueError(f"Source has {sum(baseline.values())} pre-existing edge/winding faults. Use Repair Solid Copy or enable Preserve Existing Openings.")
            stats["source_faults"] = sum(baseline.values())
        geometry = plan_damage(obj, settings, stats, source_mesh=source,
                               allow_open=settings.preserve_source_faults)
        def remember_cutter(kind, geo):
            cutter = add_cutter(obj, kind, geo, material_index, context,
                                solver=solver, validate=strict)
            new_cutters.append(cutter)
            geometry_by_cutter[cutter] = (kind, geo)

        for kind, geo in geometry:
            try:
                remember_cutter(kind, geo)
            except InvalidCutter:
                # A malformed sweep is never used directly as a Boolean operand.
                alternatives = solid_parts(kind, geo, context)
                if len(alternatives) == 1 and alternatives[0][0] != kind:
                    try:
                        remember_cutter(*alternatives[0])
                        continue
                    except InvalidCutter:
                        pass
                stats["rejected"] = stats.get("rejected", 0) + 1
        if new_cutters and validation != 'OFF':
            def evaluated_issues():
                context.view_layer.update()
                evaluated = obj.evaluated_get(context.evaluated_depsgraph_get()).data
                if baseline:
                    return new_mesh_faults(evaluated, baseline, tolerance)
                return mesh_issue_count(evaluated, check_vertices=False)

            faulty_result = evaluated_issues()
            if faulty_result and not strict:
                stats["reported_faults"] = True
            elif strict and faulty_result:
                # Find the Boolean(s) introducing an open or non-manifold cut;
                # preserve all the valid cuts instead of accepting visible holes.
                cutter_set = set(new_cutters)
                staged = [m for m in damage_mods(obj) if m.object in cutter_set]
                for m in staged:
                    m.show_viewport = False
                if evaluated_issues():
                    raise ValueError("The undamaged source changed during evaluation. Use Repair Solid Copy; previous damage kept.")
                def accept_group(mods):
                    if not mods:
                        return
                    for m in mods:
                        m.show_viewport = True
                    if not evaluated_issues():
                        return
                    if len(mods) == 1:
                        m = mods[0]
                        # Exact solver's more robust hole-tolerant path is
                        # slower; only turn it on for a failing individual cut.
                        if hasattr(m, "use_hole_tolerant"):
                            configure_solver(m, 'EXACT', geometry_by_cutter[m.object][0])
                            m.use_hole_tolerant = True
                            if not evaluated_issues():
                                return
                        cutter = m.object
                        kind, geo = geometry_by_cutter[cutter]
                        if kind.startswith("Wrapped"):
                            parts = solid_parts(kind, geo, context)
                            # Use a fused solid as a drop-in replacement with the
                            # same modifier position and material slots.
                            if len(parts) == 1 and parts[0][0] != kind:
                                mesh = oriented_mesh("SW " + parts[0][0], *parts[0][1])
                                if not mesh_issue_count(mesh):
                                    old_mesh = cutter.data
                                    for mat in old_mesh.materials:
                                        mesh.materials.append(mat)
                                    for face in mesh.polygons:
                                        face.material_index = material_index
                                    cutter.data = mesh
                                    if not evaluated_issues():
                                        if old_mesh.users == 0:
                                            bpy.data.meshes.remove(old_mesh)
                                        return
                                    cutter.data = old_mesh
                                bpy.data.meshes.remove(mesh)
                        m.show_viewport = False
                        obj.modifiers.remove(m)
                        new_cutters.remove(cutter)
                        remove_cutter(cutter)
                        stats["rejected"] = stats.get("rejected", 0) + 1
                        return
                    for m in mods:
                        m.show_viewport = False
                    middle = len(mods)//2
                    accept_group(mods[:middle])
                    accept_group(mods[middle:])

                accept_group(staged)
                if evaluated_issues():
                    raise ValueError("Damage introduced new topology faults; previous damage kept.")
        if geometry and not new_cutters:
            raise ValueError("No valid solid cutters remained. Try Repair Solid Copy, a shallower cut, or another seed; previous damage kept.")
    except Exception:
        for m, visible in old_visibility:
            m.show_viewport = visible
        for m in damage_mods(obj):
            if m.object in new_cutters:
                obj.modifiers.remove(m)
        for cutter in new_cutters:
            remove_cutter(cutter)
        raise
    for m in old_mods:
        obj.modifiers.remove(m)
    for cutter in old_cutters:
        if not any(m.type == 'BOOLEAN' and m.object == cutter
                   for other in bpy.data.objects for m in other.modifiers):
            remove_cutter(cutter)
    # Blender will evaluate the final stack for display after the operator.
    # Do not force a second full stack evaluation in the fast path.
    if validation != 'OFF':
        context.view_layer.update()
    if report:
        reasons = []
        if stats.get("no_surfaces"):
            reasons.append("no eligible crack surfaces")
        if stats.get("root_cap"):
            reasons.append("64-root cap")
        if stats.get("spacing_limited"):
            reasons.append("minimum spacing")
        if stats.get("path_cap"):
            reasons.append("128-path cap")
        if reasons:
            report({'WARNING'}, f"{obj.name}: placed {stats.get('roots', 0)} crack roots ({', '.join(reasons)})")
        if stats.get("reported_faults"):
            report({'WARNING'}, f"{obj.name}: result has new edge/winding faults. All planned cuts were retained (Report Only).")
        if stats.get("source_faults"):
            report({'WARNING'}, f"{obj.name}: source has {stats['source_faults']} pre-existing edge/winding faults. Repair Solid Copy can clean the source.")
        if stats.get("rejected"):
            report({'WARNING'}, f"{obj.name}: skipped {stats['rejected']} cutter(s) that would add invalid geometry.")
    return len(new_cutters)


class SW_Operator:
    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and valid_target(context.active_object)


class STONEWRIGHT_OT_generate(SW_Operator, bpy.types.Operator):
    bl_idname = "stonewright.generate"
    bl_label = "Generate / Refresh Damage"
    bl_options = {'REGISTER', 'UNDO'}
    batch: BoolProperty(default=False, options={'HIDDEN'})

    def execute(self, context):
        active = context.active_object
        settings = active.stonewright
        targets = [o for o in context.selected_objects if valid_target(o)] if self.batch else [active]
        total = 0
        failures = []
        completed = 0
        for obj in targets:
            try:
                total += generate(obj, settings, context, self.report)
                if obj != active:
                    for key in SETTINGS:
                        setattr(obj.stonewright, key, getattr(settings, key))
                completed += 1
            except Exception as exc:
                failures.append(f"{obj.name}: {exc}")
        if failures:
            self.report({'WARNING'}, "; ".join(failures))
        if completed:
            self.report({'INFO'}, f"Generated {total} cutters on {completed} object(s)")
            return {'FINISHED'}
        return {'CANCELLED'}


class STONEWRIGHT_OT_preset(SW_Operator, bpy.types.Operator):
    bl_idname = "stonewright.preset"
    bl_label = "Damage Preset"
    bl_options = {'REGISTER', 'UNDO'}
    preset: EnumProperty(items=[(k, k.title(), "") for k in PRESETS] + [("STRUCTURE", "Structure Scatter", "Area-weighted scattering with absolute crack dimensions")])

    def execute(self, context):
        settings = context.active_object.stonewright
        if self.preset == 'STRUCTURE':
            # Physical units keep cracks consistent across large meshes.
            settings.distribution = 'SPACED'
            settings.path_mode = 'WRAP'
            settings.count_mode = 'DENSITY'
            settings.scatter_density = .30
            settings.scatter_spacing = 1.2
            settings.size_mode = 'ABSOLUTE'
            settings.length_units = 1.1
            settings.width_units = .06
            settings.depth_units = .08
            settings.crack_type = 'RANDOM'
            settings.branch_iterations = 2
            settings.corner_chips = settings.edge_chips = settings.pits = 0
        else:
            settings.distribution = 'FACE'
            settings.count_mode = 'COUNT'
            settings.size_mode = 'RELATIVE'
            for key, value in zip(PRESET_KEYS, PRESETS[self.preset]):
                setattr(settings, key, value)
        return {'FINISHED'}


class STONEWRIGHT_OT_randomize(SW_Operator, bpy.types.Operator):
    bl_idname = "stonewright.randomize"
    bl_label = "New Seed and Refresh"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.active_object.stonewright
        old = s.seed
        s.seed = (old + random.SystemRandom().randrange(1, 2147483647)) % 2147483647
        try:
            generate(context.active_object, s, context, self.report)
        except Exception as exc:
            s.seed = old
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class STONEWRIGHT_OT_clear(SW_Operator, bpy.types.Operator):
    bl_idname = "stonewright.clear"
    bl_label = "Clear Damage"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        clear_damage(context.active_object)
        return {'FINISHED'}


class STONEWRIGHT_OT_cutters(SW_Operator, bpy.types.Operator):
    bl_idname = "stonewright.cutters"
    bl_label = "Show / Hide Cutters"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        cutters = owned_cutters(context.active_object)
        hide = any(not c.hide_get(view_layer=context.view_layer) for c in cutters)
        for c in cutters:
            c.hide_set(hide, view_layer=context.view_layer)
        return {'FINISHED'}


class STONEWRIGHT_OT_repair_copy(SW_Operator, bpy.types.Operator):
    bl_idname = "stonewright.repair_copy"
    bl_label = "Repair Solid Copy"
    bl_description = ("Create and select a separate solid copy: weld coincident vertices, cap open boundaries, "
                      "recalculate face winding; preserve the original object")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        obj = context.active_object
        mesh = None
        bm = bmesh.new()
        try:
            mesh = base_mesh_without_damage(obj, context)
            bm.from_mesh(mesh)
            if not bm.faces:
                raise ValueError("Source has no faces")
            extent = max(max(v.co[i] for v in bm.verts)-min(v.co[i] for v in bm.verts)
                         for i in range(3))
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=max(1e-8, extent*1e-7))
            loose = [v for v in bm.verts if not v.link_faces]
            if loose:
                bmesh.ops.delete(bm, geom=loose, context='VERTS')
            boundaries = [e for e in bm.edges if e.is_boundary]
            if boundaries:
                bmesh.ops.holes_fill(bm, edges=boundaries, sides=0)
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.normal_update()
            bm.to_mesh(mesh)
            mesh.update()
            if mesh_issue_count(mesh):
                raise ValueError("Source could not be made solid automatically. Add Solidify for flat meshes or repair overlapping/internal faces in Edit Mode.")
            copy = bpy.data.objects.new(obj.name + "_Solid", mesh)
            (obj.users_collection[0] if obj.users_collection else context.collection).objects.link(copy)
            copy.matrix_world = obj.matrix_world.copy()
            for key in SETTINGS:
                setattr(copy.stonewright, key, getattr(obj.stonewright, key))
        except Exception as exc:
            if mesh is not None and mesh.users == 0:
                bpy.data.meshes.remove(mesh)
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        finally:
            bm.free()
        for selected in list(context.selected_objects):
            selected.select_set(False)
        # The solid copy is at the same position; hide the original only in
        # this view layer to avoid z-fighting. Its mesh and render state remain intact.
        obj.hide_set(True, view_layer=context.view_layer)
        copy.select_set(True)
        context.view_layer.objects.active = copy
        self.report({'INFO'}, "Repaired solid copy selected; original preserved and hidden in the viewport. Generate damage on the copy.")
        return {'FINISHED'}


class STONEWRIGHT_OT_bake(SW_Operator, bpy.types.Operator):
    bl_idname = "stonewright.bake"
    bl_label = "Create Baked Copy"
    bl_description = "Copy the evaluated mesh (all enabled modifiers) without changing the source"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        obj = context.active_object
        depsgraph = context.evaluated_depsgraph_get()
        evaluated = obj.evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
        if not mesh.polygons:
            bpy.data.meshes.remove(mesh)
            self.report({'ERROR'}, "Evaluated mesh is empty")
            return {'CANCELLED'}
        validation = obj.stonewright.validation_mode
        if validation != 'OFF' and damage_mods(obj) and mesh_issue_count(mesh, check_vertices=False):
            allowed = False
            if obj.stonewright.preserve_source_faults:
                base = base_mesh_without_damage(obj, context)
                try:
                    faults, tolerance, has_volume = mesh_faults(base)
                    allowed = has_volume and not new_mesh_faults(mesh, faults, tolerance)
                finally:
                    bpy.data.meshes.remove(base)
            if not allowed and validation == 'REPAIR':
                bpy.data.meshes.remove(mesh)
                self.report({'ERROR'}, "Damage adds open or non-manifold edges. Refresh damage or use Repair Solid Copy before baking.")
                return {'CANCELLED'}
            self.report({'WARNING'}, "Baked copy has open or non-manifold edges; not a watertight solid.")
        copy = bpy.data.objects.new(obj.name + "_Damaged", mesh)
        (obj.users_collection[0] if obj.users_collection else context.collection).objects.link(copy)
        copy.matrix_world = obj.matrix_world.copy()
        for key in SETTINGS:
            setattr(copy.stonewright, key, getattr(obj.stonewright, key))
        # Leave source intact and visible; users can move or hide either object.
        for selected in list(context.selected_objects):
            selected.select_set(False)
        copy.select_set(True)
        context.view_layer.objects.active = copy
        self.report({'INFO'}, "Baked copy created at source position; original kept")
        return {'FINISHED'}


class STONEWRIGHT_PT_panel(bpy.types.Panel):
    bl_label = "LP Cracks Toolkit"
    bl_idname = "STONEWRIGHT_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "LP Cracks Toolkit"

    def draw(self, context):
        layout = self.layout
        obj = context.active_object
        if context.mode != 'OBJECT' or not valid_target(obj):
            layout.label(text="Select a solid mesh in Object Mode.", icon='INFO')
            return
        s = obj.stonewright
        row = layout.row(align=True)
        for key in PRESETS:
            row.operator("stonewright.preset", text=key.title()).preset = key
        layout.operator("stonewright.preset", text="Structure Scatter", icon="MOD_PARTICLES").preset = "STRUCTURE"
        box = layout.box()
        box.label(text="Variation", icon='FILE_REFRESH')
        row = box.row(align=True)
        row.prop(s, "seed")
        row.operator("stonewright.randomize", text="", icon='FILE_REFRESH')
        box.prop(s, "unique_seed")
        box = layout.box()
        box.label(text="Cracks")
        box.prop(s, "crack_type")
        placement = box.box()
        placement.label(text="Surface Distribution")
        placement.prop(s, "distribution")
        placement.prop(s, "surface_filter")
        if s.distribution == 'SPACED':
            placement.prop(s, "count_mode", expand=True)
            if s.count_mode == 'DENSITY':
                placement.prop(s, "scatter_density", slider=True)
            else:
                placement.prop(s, "cracks", slider=True)
            placement.prop(s, "scatter_spacing", slider=True)
            placement.label(text="Spacing is per mesh; apply scale.")
        else:
            placement.prop(s, "cracks", slider=True)
        shape = box.box()
        shape.label(text="Crack Shape")
        shape.prop(s, "path_mode")
        if s.path_mode == 'WRAP':
            shape.prop(s, "wrap_max_angle", slider=True)
            shape.prop(s, "wrap_max_crossings", slider=True)
            shape.label(text="Increase Length to reach edges.")
        shape.prop(s, "size_mode")
        keys = ("length_units", "width_units", "depth_units") if s.size_mode == 'ABSOLUTE' else ("crack_length", "crack_width", "crack_depth")
        for key in keys:
            shape.prop(s, key, slider=True)
        for key in ("length_variation", "direction_angle", "direction_variation",
                    "jaggedness", "segments", "tip_taper"):
            shape.prop(s, key, slider=True)
        if s.crack_type in {'Y', 'RANDOM'}:
            branch = box.box()
            branch.label(text="Recursive Branching")
            for key in ("branch_iterations", "branch_angle", "branch_angle_variation",
                        "branch_probability", "branch_length_falloff", "branch_thickness_falloff"):
                branch.prop(s, key, slider=True)
            paths = 2**(s.branch_iterations + 1) - 1
            branch.label(text=f"Up to {paths} paths per Y fracture")
            if s.crack_type == 'Y' and paths*s.cracks > 128 and not (s.distribution == 'SPACED' and s.count_mode == 'DENSITY'):
                branch.label(text="Count limited by path budget", icon='INFO')
        box = layout.box()
        box.label(text="Chips & Broken Edges")
        box.prop(s, "corner_chips", slider=True)
        box.prop(s, "edge_chips", slider=True)
        if s.corner_chips or s.edge_chips:
            box.prop(s, "chip_size", slider=True)
            box.prop(s, "chip_depth", slider=True)
            box.prop(s, "sharp_angle", slider=True)
        box = layout.box()
        box.label(text="Surface Pits")
        box.prop(s, "pits", slider=True)
        if s.pits:
            box.prop(s, "pit_size", slider=True)
        layout.prop(s, "cut_material")
        safety = layout.box()
        safety.label(text="Boolean & Validation", icon='MOD_BOOLEAN')
        safety.prop(s, "boolean_solver")
        if s.boolean_solver == 'MANIFOLD' and 'MANIFOLD' not in available_solvers():
            safety.label(text="Manifold unavailable; using Float/Fast.", icon='INFO')
        safety.prop(s, "validation_mode")
        if s.validation_mode == 'OFF':
            safety.label(text="All planned cuts retained.")
        safety = layout.box()
        safety.label(text="Source Geometry", icon='MESH_DATA')
        safety.prop(s, "preserve_source_faults")
        safety.operator("stonewright.repair_copy", icon='DUPLICATE')
        layout.operator("stonewright.generate", icon='MOD_BOOLEAN')
        layout.operator("stonewright.generate", text="Generate Selected").batch = True
        row = layout.row(align=True)
        row.operator("stonewright.cutters", text="Cutters", icon='HIDE_OFF')
        row.operator("stonewright.clear", text="Clear", icon='TRASH')
        layout.operator("stonewright.bake", icon='DUPLICATE')
        layout.label(text=f"{len(damage_mods(obj))} active cuts", icon='INFO')
        layout.label(text="Change settings, then Refresh.")


classes = (STONEWRIGHT_Settings, STONEWRIGHT_OT_generate, STONEWRIGHT_OT_preset,
           STONEWRIGHT_OT_randomize, STONEWRIGHT_OT_clear, STONEWRIGHT_OT_cutters,
           STONEWRIGHT_OT_repair_copy, STONEWRIGHT_OT_bake, STONEWRIGHT_PT_panel)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.stonewright = PointerProperty(type=STONEWRIGHT_Settings)


def unregister():
    del bpy.types.Object.stonewright
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
