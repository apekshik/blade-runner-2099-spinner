"""Making-of studio shots of the spinner alone: the car goes together part by part in the order build_spinner.py
builds it, in a black studio with a glossy floor pool that mirrors it and fades to black (studio, figure and floor are
those of environments/bts/studio.py, copied here).

  blender -b --factory-startup --python studio.py -- <shot>                         -> studio/<shot>.blend (to look at)
  blender -b --factory-startup --python studio.py -- <shot> --render a b <out> [--step N] [--spp N] [--scale PCT] [--workbench]
  shots and their lengths: shots.json

The scene is built from farm_bundle/ (car.blend from prep_car.py, textures/, worker.glb) and parts.json every time,
so a farm job needs only this script, parts.json, shots.json and the bundle (--bundle <dir>).  farm_bundle/ is not in
the repository (NOTES.md says how to fill it).  Two shots also read a frozen copy of one of the car's scripts, from
src/ here or from beside this file on the farm: `build` reads build_spinner.py (the hull's stations), `dirt` imports
materials.py (the lookup of the dirt masks).

How the car is taken apart: prep_car.py stored on every vertex the number of the part that made it (attribute
`part`), whether it is the mirrored copy (`mir`) and its loose piece (`isl`).  parts.json lists the parts with the
build function they came from.  A shot gives every part a start time; a geometry-nodes modifier hides a vertex until
then and slides it into place (attributes t0, dvec).
"""
import json
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SHOT = A[0] if A else ''


def opt(k, d):
    return type(d)(A[A.index(k) + 1]) if k in A else d


BUNDLE = os.path.abspath(opt('--bundle', os.path.join(HERE, 'farm_bundle')))
SRC = os.path.join(HERE, 'src') if os.path.isdir(os.path.join(HERE, 'src')) else HERE      # on the farm the two scripts lie beside this one
FPS = 24
R = math.radians
T = Matrix.Translation
INFO = json.load(open(os.path.join(HERE, 'parts.json')))
TABLE = INFO['table']
SHOTS = json.load(open(os.path.join(HERE, 'shots.json')))
LAMP = 0.12            # the lamps are an emissive mesh made for daylight (strength 180): this much of it in the dark studio


def smoother(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * t * (t * (6 * t - 15) + 10)


def frame_of(sec):
    return sec * FPS + 1


# interior.py is one long function: its sections, by line (see the comment rules in src/interior.py)
def section(row):
    if row['fn'] != 'interior':
        return row['fn']
    l = row['iline']
    for name, end in (('shell', 108), ('seats', 184), ('console', 267), ('dash', 338), ('monitor', 407), ('sticks', 451), ('pedals', 464), ('overhead', 488)):
        if l < end:
            return name
    return 'liners'


for r_ in TABLE:
    r_['sec'] = section(r_)

# ------------------------------------------------------------------------------------------------ the car
def load_car():
    with bpy.data.libraries.load(os.path.join(BUNDLE, 'car.blend')) as (src, dst):
        dst.objects = list(src.objects)
    st = bpy.data.collections.new('stage')
    bpy.context.scene.collection.children.link(st)
    obs = {o.name: o for o in dst.objects if o is not None}
    for o in obs.values():
        st.objects.link(o)
    bpy.context.view_layer.update()
    return obs


def attr(me, name, n=1, dtype=np.float32, key='value'):
    a = np.empty(len(me.vertices) * n, dtype)
    me.attributes[name].data.foreach_get(key, a)
    return a.reshape(-1, n) if n > 1 else a


GROUPS = {}


def assemble_group(per):
    """Geometry nodes: a vertex is hidden before frame t0, then slides in from dvec over `per` frames (ease out)."""
    if per in GROUPS:
        return GROUPS[per]
    ng = bpy.data.node_groups.new(f'assemble_{per}', 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi, go, time = N.new('NodeGroupInput'), N.new('NodeGroupOutput'), N.new('GeometryNodeInputSceneTime')

    def named(name, typ):
        a = N.new('GeometryNodeInputNamedAttribute')
        a.data_type = typ
        a.inputs['Name'].default_value = name
        return a.outputs['Attribute']

    def math_(op, a, b=None, clamp=False):
        m = N.new('ShaderNodeMath')
        m.operation, m.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        return m.outputs[0]

    t0, dvec = named('t0', 'FLOAT'), named('dvec', 'FLOAT_VECTOR')
    dele = N.new('GeometryNodeDeleteGeometry')
    dele.domain = 'POINT'
    L.new(gi.outputs[0], dele.inputs['Geometry'])
    L.new(math_('LESS_THAN', time.outputs['Frame'], t0), dele.inputs['Selection'])
    u = math_('DIVIDE', math_('SUBTRACT', time.outputs['Frame'], t0), float(per), clamp=True)
    left = math_('POWER', math_('SUBTRACT', 1.0, u), 3.0)
    sc = N.new('ShaderNodeVectorMath')
    sc.operation = 'SCALE'
    L.new(dvec, sc.inputs[0])
    L.new(left, sc.inputs['Scale'])
    sp = N.new('GeometryNodeSetPosition')
    L.new(dele.outputs[0], sp.inputs['Geometry'])
    L.new(sc.outputs[0], sp.inputs['Offset'])
    L.new(sp.outputs[0], go.inputs[0])
    GROUPS[per] = ng
    return ng


def schedule(obs, when, per=10):
    """when(row) -> None: there from the first frame | False: never | (start s, span s, drop) | ('field', f):
    drop is a world vector the part comes in along, or None for a fall of a size that suits the part; a part of several
    loose pieces (a row of teeth, a set of screws) arrives piece by piece over `span`; f(world rest positions) ->
    seconds, for a skin that grows instead of arriving."""
    rows = {}
    for r in TABLE:
        rows.setdefault(r['obj'], []).append(r)
    shown = 0
    for name, ob in obs.items():
        if ob.type != 'MESH':
            continue
        me = ob.data
        n = len(me.vertices)
        key = attr(me, 'part', dtype=np.int32).astype(np.int64) * 2 + attr(me, 'mir', dtype=np.int32)
        isl = attr(me, 'isl', dtype=np.int32)
        rest = attr(me, 'rest_p', 3, key='vector')
        t0 = np.zeros(n, np.float32)
        dv = np.zeros((n, 3), np.float32)
        rinv = np.array(ob.matrix_world.to_3x3().inverted())
        moved = False
        for r in rows.get(name, ()):
            w = when(r)
            if w is None:
                continue
            moved = True
            sel = key == r['pid'] * 2 + r['mir']
            if w is False:
                t0[sel] = 1e9
                continue
            shown += 1
            if w[0] == 'field':
                t0[sel] = np.round(frame_of(w[1](rest[sel])))
                continue
            start, span, drop = w
            u, inv = np.unique(isl[sel], return_inverse=True)
            t0[sel] = np.round(frame_of(start + span * inv / max(len(u), 1)))
            if drop is None:
                size = float(np.linalg.norm(np.array(r['hi']) - np.array(r['lo'])))
                drop = (0.0, 0.0, min(max(0.35 * size, 0.10), 1.1))
            dv[sel] = rinv @ np.array(drop, float)
        if not moved:
            continue
        for nm, typ, arr, k in (('t0', 'FLOAT', t0, 'value'), ('dvec', 'FLOAT_VECTOR', dv.ravel(), 'vector')):
            at = me.attributes.get(nm) or me.attributes.new(nm, typ, 'POINT')
            at.data.foreach_set(k, np.ascontiguousarray(arr))
        md = ob.modifiers.new('assemble', 'NODES')
        md.node_group = assemble_group(per)
    return shown


def in_order(rows, t0, t1, drop=None, piece=0.25):
    """Start times for rows in the order they were built, spread over t0..t1 seconds: {(obj, pid, mir): (start, span, drop)}.
    drop: a vector, None, or a function of the row."""
    pids = sorted({r['pid'] for r in rows})
    step = (t1 - t0) / max(len(pids), 1)
    out = {}
    for r in rows:
        d = drop(r) if callable(drop) else drop
        out[(r['obj'], r['pid'], r['mir'])] = (t0 + step * pids.index(r['pid']), min(piece, step * 2.0) if r['pieces'] > 1 else 0.0, d)
    return out


def worker(loc, face):
    """The scale figure, 1.75 m, feet at loc, looking towards a camera at azimuth `face` (degrees; 0 = on the -Y
    side).  It is a generated figure of a worker (farm_bundle/worker.glb, not in the repository: any figure in a
    GLB will do), the one thing in these shots that is not built by script."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(BUNDLE, 'worker.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    bpy.context.view_layer.update()
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.data.transform(mw)
        o.matrix_world = Matrix.Identity(4)
    for o in new:
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    me = ob.data
    co = np.array([v.co[:] for v in me.vertices])
    lo, hi = co.min(axis=0), co.max(axis=0)
    s = 1.75 / (hi[2] - lo[2])
    me.transform(Matrix.Scale(s, 4) @ T((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    for p in me.polygons:
        p.use_smooth = True
    for m in me.materials:
        b = m.node_tree.nodes.get('Principled BSDF') if m and m.use_nodes else None
        if b:
            b.inputs['Emission Strength'].default_value = 0.0
    ob.name = 'worker'
    ob.matrix_world = T(loc) @ Matrix.Rotation(R(face + 20), 4, 'Z')   # the imported figure faces -Y
    return ob


# ------------------------------------------------------------------------------------------------ studio
def sph(az, el):
    az, el = R(az), R(el)
    return V((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))


def studio(az, floor_z=0.0, pool=4.4, centre=(0.0, 0.0), spp=64, level=1.0, energy=(5.0, 4.5, 0.9), key_el=37.0, rim=(150.0, 38.0)):
    """Black world, a floor pool under the piece (glossy blue-grey, roughness 0.16, falling off to black),
    three suns placed from the camera's middle azimuth `az`: a warm key 35 degrees to its left, a cool light from
    behind (rim: degrees round from the camera, elevation), a weak fill from the right.  The light from behind is kept
    off the line the camera's view mirrors to, in the floor (a camera looking down wants it high) and in the windshield
    (which mirrors a point about 45 degrees up behind the car): on that line it is a white sheet."""
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = spp
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.sample_clamp_indirect = 6.0
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.fps = FPS
    sc.render.image_settings.file_format = 'PNG'
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    w = bpy.data.worlds.new('studio')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0, 0, 0, 1)
    bg.inputs['Strength'].default_value = 1.0
    sc.world = w
    s = 400.0
    me = bpy.data.meshes.new('floor')
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    fl = bpy.data.objects.new('floor', me)
    fl.location.z = floor_z
    m = bpy.data.materials.new('floor')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    ctr = nt.nodes.new('ShaderNodeVectorMath')
    ctr.operation = 'SUBTRACT'
    ctr.inputs[1].default_value = (centre[0], centre[1], floor_z)
    nt.links.new(geo.outputs['Position'], ctr.inputs[0])
    nt.links.new(ctr.outputs[0], ln.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHERSTEP'
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = pool * 0.8, pool * 3.2
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1.0, 0.0
    nt.links.new(ln.outputs['Value'], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (0, 0, 0, 1)
    mix.inputs['B'].default_value = (0.05, 0.075, 0.085, 1)
    nt.links.new(mr.outputs['Result'], mix.inputs['Factor'])
    nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.16
    b.inputs['Specular IOR Level'].default_value = 0.7
    blk = nt.nodes.new('ShaderNodeBsdfDiffuse')
    blk.inputs['Color'].default_value = (0, 0, 0, 1)
    ms = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(mr.outputs['Result'], ms.inputs[0])
    nt.links.new(blk.outputs[0], ms.inputs[1])
    nt.links.new(b.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    me.materials.append(m)
    sc.collection.objects.link(fl)
    global FADE, CENTRE, FLOOR_Z
    FADE, CENTRE, FLOOR_Z = mr, ctr, floor_z

    def sun(name, d, e, color, angle):
        l = bpy.data.lights.new(name, 'SUN')
        l.energy, l.color, l.angle = e * level, color, R(angle)
        o = bpy.data.objects.new(name, l)
        o.rotation_euler = V(d).to_track_quat('Z', 'Y').to_euler()   # a sun shines along its -Z: Z points at the sun
        sc.collection.objects.link(o)

    sun('key', sph(az - 35, key_el), energy[0], (1.0, 0.84, 0.68), 6.0)
    sun('rim', sph(az + rim[0], rim[1]), energy[1], (0.60, 0.80, 1.0), 6.0)
    sun('fill', sph(az + 60, 34), energy[2], (0.85, 0.90, 1.0), 20.0)


def pool_keys(keys):
    """(seconds, radius, (x, y)) ...: the floor pool moves and grows with the frame."""
    for sec, rad, c in keys:
        f = int(round(frame_of(sec)))
        for name, k in (('From Min', 0.8), ('From Max', 3.2)):
            FADE.inputs[name].default_value = rad * k
            FADE.inputs[name].keyframe_insert('default_value', frame=f)
        CENTRE.inputs[1].default_value = (c[0], c[1], FLOOR_Z)
        CENTRE.inputs[1].keyframe_insert('default_value', frame=f)


def cabin_lamp(energy=14.0, loc=(0.0, 0.05, 1.42), size=0.5):
    """A soft lamp under the roof spine: without one the cabin is a black hole in the studio (render_spinner.py does the same)."""
    l = bpy.data.lights.new('cabin_lamp', 'AREA')
    l.energy, l.size, l.color = energy, size, (1.0, 0.93, 0.84)
    o = bpy.data.objects.new('cabin_lamp', l)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


def smooth_track(t, ks, vals, sigma):
    """Values at the keys, joined by straight lines and then blurred (so the move never stops dead at a key and is
    already under way at the first frame unless two keys hold it still)."""
    vals = np.asarray(vals, float)
    k = int(3 * sigma)
    dt = t[1] - t[0]
    tt = np.concatenate([t[0] - dt * np.arange(k, 0, -1), t, t[-1] + dt * np.arange(1, k + 1)])

    def lin(x):
        y = np.interp(x, ks, vals)
        if len(ks) > 1:
            lo, hi = x < ks[0], x > ks[-1]
            y[lo] = vals[0] + (x[lo] - ks[0]) * (vals[1] - vals[0]) / (ks[1] - ks[0])
            y[hi] = vals[-1] + (x[hi] - ks[-1]) * (vals[-1] - vals[-2]) / (ks[-1] - ks[-2])
        return y
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma) ** 2)
    return np.convolve(lin(tt), w / w.sum(), mode='valid')


def camera(total, keys, shift=0.03, sigma=9.0, fstop=None, zmin=0.10):
    """keys: (seconds, target, azimuth, elevation, distance, lens mm).  Azimuth 0 looks at the car's nose, 90 at its left
    side.  One smooth move through the keys; the focus (if fstop) stays on the target."""
    sc = bpy.context.scene
    cd = bpy.data.cameras.new('cam')
    cd.sensor_width = 36.0
    cd.clip_start, cd.clip_end = 0.02, 2000.0
    cd.shift_y = shift        # the piece sits a little under the middle of the frame: the captions are at the top
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
    cam = bpy.data.objects.new('cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    t = (np.arange(1, total + 1) - 1) / FPS
    ks = np.array([k[0] for k in keys], float)
    tr = lambda vals: smooth_track(t, ks, vals, sigma)
    tgt = np.stack([tr([k[1][i] for k in keys]) for i in range(3)], 1)
    az, el = tr([k[2] for k in keys]), tr([k[3] for k in keys])
    dist, lens = np.exp(tr([math.log(k[4]) for k in keys])), tr([k[5] for k in keys])
    for i in range(total):
        c = V(tgt[i])
        p = c + float(dist[i]) * sph(float(az[i]), float(el[i]))
        p.z = max(p.z, FLOOR_Z + zmin)
        cam.location = p
        cam.rotation_euler = (c - p).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=i + 1)
        cam.keyframe_insert('rotation_euler', frame=i + 1)
        cd.lens = float(lens[i])
        cd.keyframe_insert('lens', frame=i + 1)
        if fstop:
            cd.dof.focus_distance = (c - p).length
            cd.dof.keyframe_insert('focus_distance', frame=i + 1)
    sc.frame_start, sc.frame_end = 1, total
    return cam


def key_value(owner, path, keys, index=-1, ease=True):
    """(seconds, value) keys on owner.path, eased."""
    from bpy_extras import anim_utils
    for sec, v in keys:
        if index >= 0:
            getattr(owner, path)[index] = v
        else:
            setattr(owner, path, v)
        owner.keyframe_insert(path, index=index, frame=int(round(frame_of(sec))))
    idd = owner.id_data
    ad = idd.animation_data
    for fc in anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
        for kp in fc.keyframe_points:
            if fc.data_path.endswith(path) or path in fc.data_path:
                kp.interpolation = 'SINE' if ease else 'LINEAR'
                kp.easing = 'EASE_IN_OUT'


# ------------------------------------------------------------------------------------------------ surfaces
CLAY = (0.215, 0.215, 0.205)


def clay_bsdf(nt):
    c = nt.nodes.new('ShaderNodeBsdfPrincipled')
    c.inputs['Base Color'].default_value = (*CLAY, 1)
    c.inputs['Roughness'].default_value = 0.48
    return c


def is_glass(o):
    return o.name.endswith('glass')


def clean_glass(nt):
    """Clear glass for the grey model (the dirt on the panes is surface work and comes with the surfaces).  Shadow rays
    pass, or the suns would not reach the cabin."""
    g = nt.nodes.new('ShaderNodeBsdfPrincipled')
    g.inputs['Base Color'].default_value = (0.86, 0.93, 0.91, 1)
    g.inputs['Roughness'].default_value = 0.03
    g.inputs['IOR'].default_value = 1.5
    g.inputs['Transmission Weight'].default_value = 1.0
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value = (0.9, 0.93, 0.92, 1)
    lp = nt.nodes.new('ShaderNodeLightPath')
    mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0])
    nt.links.new(g.outputs[0], mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    return mx.outputs[0]


def clay(obs):
    """The model as modelled: one grey on everything but the glass."""
    m = bpy.data.materials.new('clay')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*CLAY, 1)
    b.inputs['Roughness'].default_value = 0.48
    gm = bpy.data.materials.new('clean_glass')
    gm.use_nodes = True
    gm.node_tree.links.new(clean_glass(gm.node_tree), gm.node_tree.nodes['Material Output'].inputs['Surface'])
    for o in obs.values():
        if o.type == 'MESH':
            for i in range(len(o.data.materials)):
                o.data.materials[i] = gm if is_glass(o) else m


def lamps(obs, level=LAMP):
    """The lamp mesh's strength for the dark studio; returns the sockets to key."""
    socks = []
    for m in obs['lights'].data.materials:
        for n in m.node_tree.nodes:
            if n.bl_idname == 'ShaderNodeBsdfPrincipled':
                n.inputs['Emission Strength'].default_value *= level
                socks.append(n.inputs['Emission Strength'])
    return socks


def reveal(obs, direction, soft=0.12, mid=None):
    """Every baked material gets a grey twin and a front that sweeps along `direction` (world): behind the front the
    grey, ahead of it the baked surface.  mid(node tree) -> a shader shown between two fronts (front1: grey to mid,
    front2: mid to baked).  Returns the node group; key its nodes front1 / front2 (a position along direction)."""
    ng = bpy.data.node_groups.new('reveal', 'ShaderNodeTree')
    for nm in ('k1', 'k2'):
        ng.interface.new_socket(nm, in_out='OUTPUT', socket_type='NodeSocketFloat')
    out = ng.nodes.new('NodeGroupOutput')
    geo = ng.nodes.new('ShaderNodeNewGeometry')
    dot = ng.nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    ng.links.new(geo.outputs['Position'], dot.inputs[0])
    dot.inputs[1].default_value = V(direction).normalized()
    for i in (1, 2):
        val = ng.nodes.new('ShaderNodeValue')
        val.name = f'front{i}'
        val.outputs[0].default_value = -100.0
        sub = ng.nodes.new('ShaderNodeMath')
        sub.operation = 'SUBTRACT'
        ng.links.new(val.outputs[0], sub.inputs[0])
        ng.links.new(dot.outputs['Value'], sub.inputs[1])
        div = ng.nodes.new('ShaderNodeMath')
        div.operation, div.use_clamp = 'DIVIDE', True
        ng.links.new(sub.outputs[0], div.inputs[0])
        div.inputs[1].default_value = soft
        ng.links.new(div.outputs[0], out.inputs[i - 1])
    done = set()
    for o in obs.values():
        if o.type != 'MESH':
            continue
        for m in o.data.materials:
            if m.name in done:
                continue
            done.add(m.name)
            nt = m.node_tree
            mo = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputMaterial')
            b = mo.inputs['Surface'].links[0].from_socket
            g = nt.nodes.new('ShaderNodeGroup')
            g.node_tree = ng
            first = clean_glass(nt) if is_glass(o) else clay_bsdf(nt).outputs[0]
            if mid and not is_glass(o):
                m1 = nt.nodes.new('ShaderNodeMixShader')
                nt.links.new(g.outputs['k1'], m1.inputs[0])
                nt.links.new(first, m1.inputs[1])
                nt.links.new(mid(nt), m1.inputs[2])
                first = m1.outputs[0]
            m2 = nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(g.outputs['k2'], m2.inputs[0])
            nt.links.new(first, m2.inputs[1])
            nt.links.new(b, m2.inputs[2])
            nt.links.new(m2.outputs[0], mo.inputs['Surface'])
    return ng


def front_keys(ng, which, keys):
    n = ng.nodes[which]
    for sec, v in keys:
        n.outputs[0].default_value = v
        n.outputs[0].keyframe_insert('default_value', frame=int(round(frame_of(sec))))
    from bpy_extras import anim_utils
    ad = ng.animation_data
    for fc in anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


# the six masks AnyWreck gave the cabin, and the flat colour each is shown in (the legend in build.sh uses the same)
# (laid one over the other in this order: the damp mask is a broad field and goes underneath at part strength)
WEAR_COLOURS = (('wet', (0.42, 0.12, 0.70), 0.45), ('soil', (0.92, 0.72, 0.10), 1.0), ('streak', (0.12, 0.42, 1.0), 1.0),
                ('rust', (0.90, 0.30, 0.05), 1.0), ('grime', (0.08, 0.60, 0.18), 1.0), ('edge', (0.95, 0.95, 0.95), 1.0))


def wear_mid():
    """The cabin's dirt field as flat colour, as spinner/wear_view.py shows it: the lookup is materials.wear_group()
    itself (the snapshot in src/), reading textures/cabin_wear_*.png by each vertex's rest position."""
    sys.path.insert(0, SRC)
    import materials
    materials.HERE = BUNDLE
    materials.WEARJ = os.path.join(BUNDLE, 'textures', 'cabin_wear.json')
    wg = materials.wear_group()

    def mid(nt):
        g = nt.nodes.new('ShaderNodeGroup')
        g.node_tree = wg
        col = None
        for name, c, wgt in WEAR_COLOURS:
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            if wgt < 1.0:
                ml = nt.nodes.new('ShaderNodeMath')
                ml.operation = 'MULTIPLY'
                nt.links.new(g.outputs[name], ml.inputs[0])
                ml.inputs[1].default_value = wgt
                nt.links.new(ml.outputs[0], mx.inputs['Factor'])
            else:
                nt.links.new(g.outputs[name], mx.inputs['Factor'])
            if col is None:
                mx.inputs['A'].default_value = (0.11, 0.11, 0.115, 1)
            else:
                nt.links.new(col, mx.inputs['A'])
            mx.inputs['B'].default_value = (*c, 1)
            col = mx.outputs['Result']
        # the colours go on as paint, lit like the grey (as pure emission the shapes under them cannot be read)
        e = clay_bsdf(nt)
        e.inputs['Roughness'].default_value = 0.6
        on = nt.nodes.new('ShaderNodeMix')               # what interior.py did not build has no dirt field: it stays grey
        on.data_type = 'RGBA'
        nt.links.new(g.outputs['on'], on.inputs['Factor'])
        on.inputs['A'].default_value = (*CLAY, 1)
        nt.links.new(col, on.inputs['B'])
        nt.links.new(on.outputs['Result'], e.inputs['Base Color'])
        return e.outputs[0]
    return mid


# ------------------------------------------------------------------------------------------------ the hull's stations
def stations():
    """The five stations the rear hull is lofted through, read from the lines of build_spinner.py that define them,
    as thin bright loops (file axes: x = the car's left, y = rearwards)."""
    ns = {}
    for line in open(os.path.join(SRC, 'build_spinner.py')).read().splitlines():
        if re.match(r'^(SP, ZR|YD, ZD|YS, ZS|ZK|YB, ZB|ST_[A-E]) = ', line):
            exec(line, ns)
    m = bpy.data.materials.new('guide')
    m.use_nodes = True
    nt = m.node_tree
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (0.55, 0.80, 1.0, 1)
    e.inputs['Strength'].default_value = 2.5
    nt.links.new(e.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    out = []
    for nm in 'ABCDE':
        half = ns['ST_' + nm]
        loop = [V((p[1], -p[0], p[2])) for p in half] + [V((-p[1], -p[0], p[2])) for p in reversed(half)]
        cu = bpy.data.curves.new('station_' + nm, 'CURVE')
        cu.dimensions = '3D'
        sp = cu.splines.new('POLY')
        sp.points.add(len(loop) - 1)
        for q, p in zip(sp.points, loop):
            q.co = (*p, 1.0)
        sp.use_cyclic_u = True
        cu.bevel_depth, cu.bevel_resolution = 0.011, 3
        cu.materials.append(m)
        o = bpy.data.objects.new('station_' + nm, cu)
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def pop(ob, on, off=None):
    """An object that is not there before `on` seconds (and again after `off`)."""
    from bpy_extras import anim_utils
    keys = [(frame_of(on) - 1, 0.0), (frame_of(on), 1.0)] + ([(frame_of(off), 1.0), (frame_of(off) + 1, 0.0)] if off else [])
    for f, v in keys:
        ob.scale = (v, v, v)
        ob.keyframe_insert('scale', frame=int(round(f)))
    ad = ob.animation_data
    for fc in anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'


def turn(ob, keys, axis=0):
    """(seconds, degrees) keys added to the object's rest rotation about its local axis (the moving groups' pivots and
    axes are those of spinner_info.json: every one turns about its local X)."""
    rest = ob.rotation_euler[axis]
    key_value(ob, 'rotation_euler', [(s, rest + R(d)) for s, d in keys], index=axis)


def car_floor(obs):
    z = min(float(attr(o.data, 'rest_p', 3, key='vector')[:, 2].min()) for o in obs.values() if o.type == 'MESH')
    return z - 0.002


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def finish(total):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, total
    if '--render' not in A:
        out = os.path.join(HERE, 'studio', SHOT + '.blend')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        sc.frame_set(1)
        bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
        print('SAVED', out, 'frames', total)
        return
    i = A.index('--render')
    a, b, out = int(A[i + 1]), min(int(A[i + 2]), total), A[i + 3]
    step = opt('--step', 1)
    if '--workbench' in A:
        sc.render.engine = 'BLENDER_WORKBENCH'
        sc.display.shading.light = 'STUDIO'
        sc.display.shading.color_type = 'SINGLE'
        sc.display.shading.single_color = (0.6, 0.6, 0.6)
        sc.display.shading.show_shadows = False
        sc.display.shading.show_cavity = True
        sc.view_settings.view_transform = 'Standard'
        for o in sc.objects:
            if o.type == 'MESH' and (is_glass(o) or o.name == 'floor'):
                o.hide_render = True
    else:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        sc.cycles.device = 'GPU'
        sc.cycles.denoiser = 'OPTIX'
    if '--spp' in A:
        sc.cycles.samples = opt('--spp', 64)
    sc.render.resolution_percentage = opt('--scale', 100)
    os.makedirs(out, exist_ok=True)
    import time
    for f in range(a, b + 1, step):
        t0 = time.time()
        sc.frame_set(f)
        sc.render.filepath = os.path.join(out, f'f_{f:04d}.png')
        bpy.ops.render.render(write_still=True)
        print('rendered', f, round(time.time() - t0, 1), 's', flush=True)


def rows_where(f):
    return [r for r in TABLE if f(r)]


def plan(*dicts):
    """Join in_order() results into a when(row) for schedule(): rows not named are there from the first frame."""
    d = {}
    for x in dicts:
        d.update(x)
    return lambda r: d.get((r['obj'], r['pid'], r['mir']))


if SHOT not in SHOTS:
    sys.exit(__doc__)
total = int(round(SHOTS[SHOT] * FPS))
fresh()
obs = load_car()
FZ = car_floor(obs)
ORDER = ('hull', 'doors', 'windshield', 'engine', 'pods', 'roofgear', 'tail', 'belly')

if SHOT == 'build':
    # The whole car in the order build_spinner.py runs: hull (its five stations first, the skin lofted through them),
    # doors, windshield, engine bay, pods, roof equipment, tail, belly, then the cabin (interior.py).  Grey, as modelled.
    H = 1.3                                                    # seconds on the figure before anything appears
    WIN = {'hull': (2.5, 3.3), 'doors': (3.4, 4.8), 'windshield': (4.9, 6.4), 'engine': (6.5, 7.9), 'pods': (8.0, 9.8), 'roofgear': (9.9, 11.3),
           'tail': (11.4, 12.8), 'belly': (12.9, 13.4), 'interior': (13.6, 15.8)}
    d = {}
    for fn, (a, b) in WIN.items():
        d.update(in_order(rows_where(lambda r: r['fn'] == fn and r['name'] != 'hull_rear'), H + a, H + b, drop=(0.0, 0.0, 0.3) if fn == 'interior' else None))
    base = plan(d)
    skin = lambda w: H + 0.9 + 1.5 * np.clip((w[:, 1] - 0.55) / 2.1, 0, 1)

    def when(r):
        if r['name'] == 'hull_rear':
            return ('field', skin)
        return base(r) or False
    n = schedule(obs, when)
    for i, o in enumerate(stations()):
        pop(o, H + 0.05 + 0.17 * i, H + 3.2 + 0.05 * i)
    clay(obs)
    print('BUILD parts shown', n, 'windows', {k: (round(H + a, 2), round(H + b, 2)) for k, (a, b) in WIN.items()})
    fig = (-2.15, -2.95)
    wk = worker((fig[0], fig[1], FZ), 34)
    studio(45, floor_z=FZ)
    pool_keys(((0, 1.7, fig), (0.35, 1.7, fig), (H + 1.2, 4.6, (-0.3, -0.3))))
    camera(total, ((0, (fig[0], fig[1], FZ + 0.95), 30, 5, 5.4, 40), (0.35, (fig[0], fig[1], FZ + 0.95), 30, 5, 5.4, 40),
                   (H + 0.9, (-0.50, -0.45, 0.72), 37, 9, 10.4, 40), (SHOTS[SHOT], (-0.15, -0.15, 0.70), 62, 13, 9.3, 40)))

elif SHOT in ('eng', 'pod', 'roof', 'tail'):
    # A close pass over one of the dense places while its parts go in again, in the order its function builds them.
    if SHOT == 'eng':
        rows = rows_where(lambda r: r['fn'] == 'engine')
        d = in_order(rows, 0.35, 3.3, drop=(0.0, -0.55, 0.10))
        az = 4
        cam = ((0, (0.0, -1.62, 0.62), -16, 11, 5.1, 70), (SHOTS[SHOT], (0.0, -1.62, 0.62), 18, 15, 4.1, 70))
    elif SHOT == 'pod':
        rows = rows_where(lambda r: r['fn'] == 'pods' and r['mir'] == 0)

        def drop(r):
            n = r['name']
            if n.startswith(('pod_lamp', 'pod_lens', 'pod_leds', 'pod_hood', 'pod_collar', 'pod_rim')):
                return (0.0, -0.45, 0.0)
            if n.startswith(('pod_inbox', 'dh_', 'pod_dplate', 'pod_peg', 'pod_neck', 'pod_root', 'neck_rib')):
                return (-0.35, 0.0, 0.0)
            if n.startswith(('tyre', 'tread', 'hub', 'axle')):
                return (0.0, 0.0, 0.0)
            return (0.45, 0.0, 0.0) if n != 'pod_shell' else (0.0, 0.0, 0.6)
        d = in_order(rows, 0.35, 3.6, drop=drop)
        az = 45
        cam = ((0, (0.90, -2.05, 0.38), 22, 7, 4.9, 60), (SHOTS[SHOT], (0.95, -1.95, 0.38), 66, 9, 4.3, 60))
    elif SHOT == 'roof':
        rows = rows_where(lambda r: r['fn'] == 'roofgear')
        d = in_order(rows, 0.35, 3.3, drop=(0.0, 0.0, 0.45))
        az = 70
        cam = ((0, (0.0, 1.15, 1.58), 36, 21, 4.9, 60), (SHOTS[SHOT], (0.0, 1.18, 1.58), 98, 17, 4.4, 60))
    else:
        rows = rows_where(lambda r: r['fn'] == 'tail')
        d = in_order(rows, 0.35, 3.3, drop=lambda r: (0.0, 0.12, 0.40) if r['name'].startswith(('bay_', 'fascia')) else (0.0, 0.5, 0.0))
        az = 185
        cam = ((0, (0.0, 2.25, 0.95), 208, 20, 5.1, 60), (SHOTS[SHOT], (0.0, 2.25, 0.95), 162, 16, 4.4, 60))
    n = schedule(obs, plan(d), per=9)
    clay(obs)
    print(SHOT.upper(), 'parts going in', n, 'of', len({r['pid'] for r in rows}), 'written')
    studio(az, floor_z=FZ, **({'pool': 2.6, 'rim': (150.0, 62.0)} if SHOT in ('roof', 'tail') else {}))
    camera(total, cam, fstop=5.6, sigma=12.0)

elif SHOT == 'cab':
    # The scissor doors lift, and the cabin goes in through the openings in the order of interior.py: shell, seats,
    # console, dash, the pilot's monitor, the two sticks, the pedals, the overhead units, the door liners.
    WIN = (('shell', 1.6, 2.5), ('seats', 2.6, 3.9), ('console', 4.0, 5.8), ('dash', 5.9, 7.4), ('monitor', 7.5, 8.3), ('sticks', 8.4, 9.3),
           ('pedals', 9.3, 9.8), ('overhead', 9.8, 10.5), ('liners', 10.5, 11.0))
    d = {}

    def drop(r):
        size = float(np.linalg.norm(np.array(r['hi']) - np.array(r['lo'])))
        return (0.0, 0.0, min(max(0.5 * size, 0.05), 0.45))
    for sec, a, b in WIN:
        d.update(in_order(rows_where(lambda r: r['fn'] == 'interior' and r['sec'] == sec), a, b, drop=drop, piece=0.2))
    base = plan(d)
    n = schedule(obs, lambda r: (base(r) or False) if r['fn'] == 'interior' else None, per=8)
    for g in ('door_L', 'door_R'):
        turn(obs[g], ((0.25, 0), (2.0, 78)))
    clay(obs)
    print('CAB parts going in', n, 'windows', WIN)
    studio(110, floor_z=FZ, key_el=44)
    cabin_lamp(10.0)
    camera(total, ((0, (0.2, -0.2, 0.90), 74, 12, 6.6, 35), (2.0, (0.2, -0.3, 0.90), 96, 14, 5.0, 35), (5.2, (0.22, -0.62, 0.80), 126, 15, 2.5, 26),
                   (SHOTS[SHOT], (0.16, -0.55, 0.78), 140, 17, 1.95, 24)), sigma=12.0)

elif SHOT == 'surf':
    # Grey, then the baked surfaces sweep over it from the nose to the tail, then the lamps come on.
    ng = reveal(obs, (0.12, 1.0, 0.10))
    front_keys(ng, 'front1', ((0, 100.0),))
    front_keys(ng, 'front2', ((0, -3.2), (1.3, -3.2), (4.3, 3.2)))
    for s in lamps(obs, 0.2):
        v = s.default_value
        for sec, k in ((0, 0.0), (5.9, 0.0), (6.7, 1.0)):
            s.default_value = v * k
            s.keyframe_insert('default_value', frame=int(round(frame_of(sec))))
    # the camera comes round from the side to the front quarter, so that the pod lamps and the bay strips face it when they light
    studio(40, floor_z=FZ)
    camera(total, ((0, (0.0, 0.0, 0.70), 70, 11, 9.7, 45), (SHOTS[SHOT], (0.0, -0.1, 0.70), 14, 9, 9.0, 45)))

elif SHOT == 'dirt':
    # The cabin through the open door: grey, then where AnyWreck put the dirt (its six masks as flat colour), then the
    # finished surfaces.
    az = 136
    ng = reveal(obs, (math.cos(R(az)), math.sin(R(az)), 0.0), soft=0.06, mid=wear_mid())
    front_keys(ng, 'front1', ((0, -2.0), (0.5, -2.0), (2.0, 1.7)))
    front_keys(ng, 'front2', ((0, -2.0), (3.7, -2.0), (5.2, 1.7)))
    for g in ('door_L', 'door_R'):
        obs[g].rotation_euler[0] += R(78)
    lamps(obs)
    studio(110, floor_z=FZ, key_el=44)
    cabin_lamp(10.0)
    camera(total, ((0, (0.16, -0.55, 0.78), 141, 17, 1.95, 24), (SHOTS[SHOT], (0.20, -0.58, 0.78), 131, 15, 1.85, 24)), sigma=12.0)

elif SHOT == 'lamp':
    # A pod lamp close: three blocks of 8 by 5 amber LEDs behind the lens, the top row white-hot.
    for s in lamps(obs):
        v = s.default_value
        for sec, k in ((0, 0.0), (0.7, 0.0), (1.3, 1.0)):
            s.default_value = v * k
            s.keyframe_insert('default_value', frame=int(round(frame_of(sec))))
    studio(20, floor_z=FZ)
    camera(total, ((0, (0.90, -2.66, 0.45), -4, 5, 2.9, 70), (SHOTS[SHOT], (0.92, -2.66, 0.44), 24, 6, 2.3, 70)), fstop=4.0, zmin=0.06)

elif SHOT in ('sticks', 'pedals'):
    # What moves in the cabin, moving through its range (spinner_info.json): the sticks 18 degrees forward to 8 back
    # about the bracket pin, the pedals 0 to 20 about the cross shaft.
    for g in ('door_L', 'door_R'):
        obs[g].rotation_euler[0] += R(78)
    lamps(obs)
    studio(120, floor_z=FZ, key_el=44)
    cabin_lamp(12.0)
    if SHOT == 'pedals':
        cabin_lamp(1.3, loc=(0.52, -0.70, 0.62), size=0.25).name = 'footwell_lamp'      # under the dash the cabin lamp does not reach
    if SHOT == 'sticks':
        for g, ph in (('lever_L', 0.0), ('lever_R', 0.25)):
            turn(obs[g], ((0.2 + ph, 0), (0.9 + ph, -18), (1.9 + ph, 8), (2.6 + ph, 0)))
        camera(total, ((0, (0.50, -0.56, 0.62), 150, 20, 1.25, 28), (SHOTS[SHOT], (0.50, -0.56, 0.62), 162, 22, 1.15, 28)), fstop=4.0)
    else:
        for g, ph in (('pedal_L', 0.0), ('pedal_R', 0.35)):
            turn(obs[g], ((0.2 + ph, 0), (0.75 + ph, 20), (1.3 + ph, 0), (1.75 + ph, 20), (2.2 + ph, 0)))
        camera(total, ((0, (0.52, -1.00, 0.40), 176, 22, 0.80, 26), (SHOTS[SHOT], (0.52, -1.00, 0.40), 184, 25, 0.72, 26)), fstop=4.0)

elif SHOT == 'doors':
    # The scissor doors through their range, 0 to 78 degrees, from the front as in the photograph the hinge was read from.
    for g in ('door_L', 'door_R'):
        turn(obs[g], ((0.5, 0), (3.2, 78)))
    lamps(obs, 0.2)
    studio(-34, floor_z=FZ, rim=(215.0, 40.0))
    camera(total, ((0, (0.0, -0.2, 1.25), -22, 6, 11.6, 50), (SHOTS[SHOT], (0.0, -0.2, 1.25), -46, 7, 11.2, 50)))

elif SHOT == 'roller':
    # The rear roller turning on its axle, under the rake of the tail.
    turn(obs['wheel_R'], ((0, 0), (SHOTS[SHOT], 300)))
    lamps(obs)
    studio(200, floor_z=FZ, key_el=20)
    camera(total, ((0, (0.0, 2.0, 0.42), 198, 3, 2.6, 60), (SHOTS[SHOT], (0.0, 2.0, 0.42), 214, 3, 2.4, 60)), fstop=4.0, zmin=0.05)

elif SHOT == 'b1':
    lamps(obs, 0.2)
    studio(140, floor_z=FZ)
    camera(total, ((0, (0.0, 0.3, 0.72), 152, 7, 8.3, 55), (SHOTS[SHOT], (0.0, 0.3, 0.72), 128, 8, 7.8, 55)))

elif SHOT == 'b2':
    lamps(obs, 0.2)
    studio(28, floor_z=FZ)
    camera(total, ((0, (0.0, -0.25, 0.70), 44, 4, 11.4, 65), (SHOTS[SHOT], (0.0, -0.25, 0.72), 24, 6, 10.4, 65)))

finish(total)
