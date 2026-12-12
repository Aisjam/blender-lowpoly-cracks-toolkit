"""Trace a polyline over an unfolded triangle adjacency graph.
All coordinates are in the original object's local space.
"""
import math
from mathutils import Vector
from mathutils.geometry import closest_point_on_tri


class SurfaceWalker:
    def __init__(self, bm):
        bm.verts.index_update()
        self.tris = []
        self.edge_map = {}
        self.face_tris = {}
        coords = [v.co for v in bm.verts]
        extent = max(max(p[i] for p in coords) - min(p[i] for p in coords) for i in range(3))
        self.eps = max(1e-8, extent * 1e-8)
        for loops in bm.calc_loop_triangles():
            ids = tuple(loop.vert.index for loop in loops)
            a, b, c = (loop.vert.co.copy() for loop in loops)
            normal = (b-a).cross(c-a)
            if normal.length <= self.eps**2:
                continue
            n = normal.normalized()
            i = len(self.tris)
            verts = (a,b,c)
            keys = [tuple(sorted((ids[j],ids[(j+1)%3]))) for j in range(3)]
            self.tris.append((verts,n,keys))
            self.face_tris.setdefault(loops[0].face, []).append(i)
            for key in keys:
                self.edge_map.setdefault(key, []).append(i)

    def normal(self, state):
        return self.tris[state[0]][1]

    def root(self, face, point, heading):
        best = None
        for index in self.face_tris.get(face, ()):
            verts, n, _ = self.tris[index]
            p = closest_point_on_tri(point, *verts)
            dsq = (p-point).length_squared
            if best is None or dsq < best[0]:
                best = dsq, index, p
        if best is None:
            return None
        _, index, p = best
        verts, n, _ = self.tris[index]
        # Move an exactly-on-edge seed slightly into its triangle.
        p = p.lerp(sum(verts, Vector())/3, 1e-6)
        h = heading - n*heading.dot(n)
        if h.length < self.eps:
            h = verts[1]-verts[0]
        return index,p,h.normalized()

    def walk(self, state, heading, distance, max_angle, crossings_left):
        """Continue a ray geodesically across edges, rotating around each hinge.
        Returns (segments, final state, transported tangent, used corners, remaining).
        """
        index,p,_ = state
        h = heading.normalized()
        remaining = distance
        segments = []
        corners = 0
        visited = 0
        n = self.tris[index][1]
        h = (h-n*h.dot(n)).normalized()
        if h.length == 0:
            return [], state, h, 0, remaining
        while remaining > self.eps and visited < 512:
            visited += 1
            verts,n,keys = self.tris[index]
            hit = None
            for j in range(3):
                a,b = verts[j],verts[(j+1)%3]
                e=b-a
                # CCW triangle: interior is to the left of this edge.
                rate = e.cross(h).dot(n)
                if rate >= -self.eps:
                    continue
                t = -e.cross(p-a).dot(n)/rate
                if t < -self.eps*10:
                    continue
                t=max(0,t)
                if hit is None or t < hit[0]:
                    hit=(t,j)
            if hit is None or hit[0] >= remaining:
                q=p+h*remaining
                if (q-p).length > self.eps:
                    segments.append((p.copy(),q.copy(),n.copy()))
                p=q
                remaining=0
                break
            t,j=hit
            q=p+h*t
            if (q-p).length > self.eps:
                segments.append((p.copy(),q.copy(),n.copy()))
            remaining-=t
            edge=keys[j]
            # Snap to the actual shared edge to eliminate floating-point drift.
            a,b=verts[j],verts[(j+1)%3]
            e=b-a
            q=a+e*max(0,min(1,(q-a).dot(e)/e.length_squared))
            if segments and (segments[-1][1]-q).length < self.eps*20:
                start,_,norm=segments[-1]
                segments[-1]=(start,q.copy(),norm)
            p=q
            adj=self.edge_map[edge]
            if len(adj)!=2:
                break
            next_i=adj[0] if adj[1]==index else adj[1]
            next_n=self.tris[next_i][1]
            angle=n.angle(next_n,0)
            corner=angle>math.radians(1)
            if angle>max_angle or (corner and corners>=crossings_left):
                break
            if corner:
                corners+=1
            # Unfold/re-fold: rotate around the shared hinge to carry tangent forward.
            h=n.rotation_difference(next_n) @ h
            h=(h-next_n*h.dot(next_n)).normalized()
            index=next_i
        return segments,(index,p,h),h,corners,max(0,remaining)

    def trace(self, state, heading, distance, steps, jaggedness, rng,
              max_angle, max_crossings, lightning=False):
        """Trace angular strokes, maintaining a transported reference direction."""
        pieces=[]
        reference=heading.normalized()
        total_corners=0
        polarity=rng.choice((-1,1))
        end_state=state
        end_heading=reference
        completed=True
        for i in range(max(1,steps)):
            n=self.normal(end_state)
            side=n.cross(reference).normalized()
            if lightning:
                turn=polarity*(-1)**i*rng.uniform(.68,1.0)*jaggedness*math.radians(60)
            else:
                turn=rng.uniform(-1,1)*jaggedness*math.radians(36)
            h=(math.cos(turn)*reference+math.sin(turn)*side).normalized()
            seg,end_state,end_heading,corners,left=self.walk(end_state,h,distance/max(1,steps),
                max_angle,max_crossings-total_corners)
            pieces.extend(seg)
            total_corners+=corners
            if left>self.eps*10:
                completed=False
                break
            # Undo temporary turn using the transported heading, preserving the frame.
            n=self.normal(end_state)
            reference=(math.cos(turn)*end_heading-math.sin(turn)*n.cross(end_heading)).normalized()
        return compact(pieces,self.eps),end_state,end_heading,total_corners,completed


def compact(pieces,eps):
    """Merge collinear, coplanar runs across triangulation edges."""
    output=[]
    for a,b,n in pieces:
        if (b-a).length<=eps:
            continue
        if output:
            pa,pb,pn=output[-1]
            pdir=(pb-pa).normalized()
            cdir=(b-a).normalized()
            if (a-pb).length<=eps*32 and pn.dot(n)>.999999 and pdir.dot(cdir)>.999999:
                output[-1]=(pa,b,n)
                continue
        output.append((a,b,n))
    return output


def reverse(pieces):
    return [(b,a,n) for a,b,n in reversed(pieces)]


def cutter_geometry(pieces, width, depth, start_taper, end_taper):
    """A mitered, closed V groove swept along the piecewise-surface path.

    Normals and lateral axes are averaged at corners and scaled to maintain
    the groove through the hinge. The triangular sections stay above/below
    the evaluated surface instead of flattening the cut into one plane.
    """
    if not pieces:
        return None
    total=sum((b-a).length for a,b,n in pieces)
    if total<1e-8:
        return None
    width=min(width,total*.28)
    above=max(width,depth*.35)
    points=[pieces[0][0]]+[p[1] for p in pieces]
    verts=[]
    count=len(points)
    for i,p in enumerate(points):
        before=pieces[max(0,i-1)]
        after=pieces[min(len(pieces)-1,i)]
        a=(before[1]-before[0]).normalized()
        b=(after[1]-after[0]).normalized()
        na,nb=before[2],after[2]
        n=(na+nb).normalized()
        if n.length<1e-8:
            n=na
        sa=na.cross(a).normalized()
        sb=nb.cross(b).normalized()
        side=(sa+sb).normalized()
        if side.length<1e-8:
            side=sa
        # Orthogonalize lateral axis to the blended normal.
        side=(side-n*side.dot(n)).normalized()
        if side.length<1e-8:
            side=sa
        nmiter=1/max(.45,min(n.dot(na),n.dot(nb)))
        smiter=1/max(.50,min(side.dot(sa),side.dot(sb)))
        taper=start_taper if i==0 else end_taper if i==count-1 else 1.0
        w=width*taper*.5*smiter
        d=depth*taper*nmiter
        o=above*nmiter
        verts.extend((p-side*w+n*o,p+side*w+n*o,p-n*d))
    faces=[(0,2,1)]
    for i in range(count-1):
        a,b=3*i,3*(i+1)
        for j in range(3):
            k=(j+1)%3
            faces.extend(((a+j,a+k,b+k),(a+j,b+k,b+j)))
    end=3*(count-1)
    faces.append((end,end+1,end+2))
    return verts,faces


def wrapped_paths(walker, face, center, direction, length, width, depth, s, rng, kind):
    root=walker.root(face,center,direction)
    if root is None:
        return []
    heading=root[2]
    max_angle=s.wrap_max_angle
    max_crossings=s.wrap_max_crossings
    def trace(state,h,amount,steps,lightning=False):
        return walker.trace(state,h,amount,steps,s.jaggedness,rng,max_angle,max_crossings,lightning)
    out=[]
    if kind!='Y':
        # A two-sided trace keeps the scatter seed near the fracture midpoint.
        left,_,_,_,_=trace(root,-heading,length*.5,max(1,s.segments//2),kind=='LIGHTNING')
        right,_,_,_,_=trace(root,heading,length*.5,max(1,s.segments-s.segments//2),kind=='LIGHTNING')
        pieces=compact(reverse(left)+right,walker.eps)
        geo=cutter_geometry(pieces,width,depth,s.tip_taper,s.tip_taper)
        return [("Wrapped Lightning" if kind=='LIGHTNING' else "Wrapped Crack",geo)] if geo else []
    iterations=s.branch_iterations
    decay=s.branch_length_falloff
    trunk_length=length/sum(decay**i for i in range(iterations+1))
    # Position trunk so its tree straddles the scatter seed rather than always
    # growing entirely from the root in one direction.
    _,start,h,_,_=walker.walk(root,-heading,length*.43,max_angle,max_crossings)
    h=-h
    def grow(state,h,level,amount,w,d):
        steps=max(2,round(s.segments*(.74**level)))
        path,end,forward,_,complete=trace(state,h,amount,steps)
        if not path:
            return
        splits=complete and level<iterations and (s.branch_probability>=1 or rng.random()<s.branch_probability)
        if level:
            overlap=min(w*1.05,amount*.2)
            back,_,_,_,_=walker.walk(state,-h,overlap,max_angle,max_crossings)
            path=compact(reverse(back)+path,walker.eps)
        if splits:
            # Parent extends a little past its true tip, ensuring a carved junction.
            ext,_,_,_,_=walker.walk(end,forward,min(w*.65,amount*.15),max_angle,max_crossings)
            path=compact(path+ext,walker.eps)
        geo=cutter_geometry(path,w,d,.90 if level else s.tip_taper,.95 if splits else s.tip_taper)
        if geo:
            out.append(("Wrapped Y Trunk" if level==0 else f"Wrapped Y Branch {level}",geo))
        if splits:
            side=walker.normal(end).cross(forward).normalized()
            for sign in (-1,1):
                angle=min(math.radians(85),s.branch_angle*rng.uniform(1-s.branch_angle_variation,1+s.branch_angle_variation))*sign
                child=(math.cos(angle)*forward+math.sin(angle)*side).normalized()
                grow(end,child,level+1,amount*decay*rng.uniform(.87,1.08),w*s.branch_thickness_falloff,d*s.branch_thickness_falloff)
    grow(start,h,0,trunk_length,width,depth)
    return out
