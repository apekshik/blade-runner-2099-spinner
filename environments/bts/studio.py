"""Making-of studio shots for the four environment sets: a piece assembles itself part by part in build order in a
black studio with a glossy floor pool, the camera opening tight on a 1.75 m figure and pulling back as the piece
grows.

  blender -b --factory-startup --python bts/studio.py -- <shot>      -> bts/studio/<shot>.blend (animated, no render)
  shots: kit_street  kit_tower  car  street  towers  field  field_tower  city

Everything is read from the frozen copies in bts/src (scripts and set .blend files copied from environments/, see
NOTES.md) and from bts/farm_bundle/spinner_baked.blend (the car as packed for the finished stills).  Nothing
outside bts/ is written.  Frames are rendered from the saved .blend by bts/render_frames.py (on the farm: bts/farm.sh).

How a piece is taken apart: every set mesh is written by envkit.Part, which appends each box, bar, pipe and lathe as
its own block of vertices, in the order the build script made them.  So the loose parts of a mesh, sorted by their
first vertex, are the build order.  A geometry-nodes modifier ("assemble") hides each part until its start frame and
lets it fall into place; the start frames are two attributes on the mesh (t0, drop).  The street is 5,400 placed
modules, so there each placed object is keyed instead.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SHOT = A[0] if A else ''


def opt(k, d):
    return type(d)(A[A.index(k) + 1]) if k in A else d


SRC = os.path.abspath(opt('--src', os.path.join(HERE, 'src')))
SPINNER = os.path.abspath(opt('--spinner', os.path.join(HERE, 'farm_bundle', 'spinner_baked.blend')))
sys.path.insert(0, SRC)
FPS = 24
R = math.radians
T = Matrix.Translation


def smoother(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * t * (t * (6 * t - 15) + 10)


# ------------------------------------------------------------------------------------------------ taking meshes apart
ITEMS = []     # (start frame, lo, hi) arrays of everything the camera has to keep in frame
HOLD = 1.7     # seconds on the figure before anything lands


def frame_of(sec):
    return (HOLD + sec) * FPS + 1


def register(start, lo, hi):
    ITEMS.append((np.atleast_1d(np.asarray(start, float)), np.atleast_2d(np.asarray(lo, float)), np.atleast_2d(np.asarray(hi, float))))


def world_co(ob):
    me = ob.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    m = np.array(ob.matrix_world)
    return co.reshape(-1, 3).astype(float) @ m[:3, :3].T + m[:3, 3]


def islands(me):
    """Loose part of every vertex, numbered 0.. in the order of each part's first vertex (= the order it was built)."""
    n = len(me.vertices)
    if not len(me.edges):
        me.update(calc_edges=True)
    ed = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', ed)
    ed = ed.reshape(-1, 2)
    lab = np.arange(n)
    while True:
        m = np.minimum(lab[ed[:, 0]], lab[ed[:, 1]])
        new = lab.copy()
        np.minimum.at(new, ed[:, 0], m)
        np.minimum.at(new, ed[:, 1], m)
        for _ in range(4):
            new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    _, inv = np.unique(lab, return_inverse=True)
    return inv


def parts(ob):
    """(island of each vertex, world lo and hi of each island)."""
    w = world_co(ob)
    inv = islands(ob.data)
    k = int(inv.max()) + 1
    lo = np.full((k, 3), np.inf)
    hi = np.full((k, 3), -np.inf)
    np.minimum.at(lo, inv, w)
    np.maximum.at(hi, inv, w)
    return inv, lo, hi


GROUPS = {}


def assemble_group(per):
    """Geometry nodes: a vertex is hidden before frame t0, then falls `drop` metres into place over `per` frames
    (ease out)."""
    if per in GROUPS:
        return GROUPS[per]
    ng = bpy.data.node_groups.new(f'assemble_{per}', 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi, go, time = N.new('NodeGroupInput'), N.new('NodeGroupOutput'), N.new('GeometryNodeInputSceneTime')

    def attr(name):
        a = N.new('GeometryNodeInputNamedAttribute')
        a.data_type = 'FLOAT'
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

    t0, drop = attr('t0'), attr('drop')
    dele = N.new('GeometryNodeDeleteGeometry')
    dele.domain = 'POINT'
    L.new(gi.outputs[0], dele.inputs['Geometry'])
    L.new(math_('LESS_THAN', time.outputs['Frame'], t0), dele.inputs['Selection'])
    u = math_('DIVIDE', math_('SUBTRACT', time.outputs['Frame'], t0), float(per), clamp=True)
    left = math_('POWER', math_('SUBTRACT', 1.0, u), 3.0)
    off = N.new('ShaderNodeCombineXYZ')
    L.new(math_('MULTIPLY', left, drop), off.inputs['Z'])
    sp = N.new('GeometryNodeSetPosition')
    L.new(dele.outputs[0], sp.inputs['Geometry'])
    L.new(off.outputs[0], sp.inputs['Offset'])
    L.new(sp.outputs[0], go.inputs[0])
    GROUPS[per] = ng
    return ng


def gn(ob, t0, drop, per=12):
    me = ob.data
    for name, arr in (('t0', t0), ('drop', drop)):
        a = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.ascontiguousarray(np.broadcast_to(np.asarray(arr, np.float32), (len(me.vertices),))))
    md = ob.modifiers.new('assemble', 'NODES')
    md.node_group = assemble_group(per)


DROP = (0.5, 25.0)   # least and most a part falls, metres; set per shot from its size


def by_parts(ob, t0, span, per=12, key=None, fit=True, drop=None, keep=None):
    """Schedule the loose parts of ob over `span` seconds from t0, in build order (or by key(lo, hi) -> sort value).
    keep(lo, hi) -> bool array: parts that are left out altogether."""
    inv, lo, hi = parts(ob)
    k = len(lo)
    order = np.arange(k) if key is None else np.argsort(key(lo, hi), kind='stable')
    rank = np.empty(k)
    rank[order] = np.arange(k)
    start = np.round(frame_of(t0 + span * rank / max(k - 1, 1)))
    size = np.linalg.norm(hi - lo, axis=1)
    d = np.clip(0.3 * size, *DROP) if drop is None else np.full(k, float(drop))
    if keep is not None:
        ok = keep(lo, hi)
        start = np.where(ok, start, 1e9)
    else:
        ok = np.ones(k, bool)
    gn(ob, start[inv], d[inv], per)
    if fit:
        register(start[ok], lo[ok], hi[ok])
    return start, lo, hi


def by_field(ob, t_of, per=8, drop=0.0, fit=True, slabs=24):
    """Schedule every vertex by a field: t_of(world coordinates) -> seconds (inf = never).  For things that grow
    ring by ring or spread over the ground rather than arrive as parts."""
    w = world_co(ob)
    sec = t_of(w)
    start = np.where(np.isfinite(sec), np.round(frame_of(np.where(np.isfinite(sec), sec, 0.0))), 1e9)
    gn(ob, start, drop, per)
    ok = start < 1e8
    if fit and ok.any():
        q = np.quantile(start[ok], np.linspace(0, 1, slabs + 1))
        for a, b in zip(q[:-1], q[1:]):
            m = ok & (start >= a) & (start <= b)
            if m.any():
                register(a, w[m].min(axis=0), w[m].max(axis=0))
    return start


def key_object(ob, start, per=12, drop=2.0):
    """Two keys on a placed object: nothing before `start`, then it falls into place (ease out)."""
    from bpy_extras import anim_utils
    z, s = ob.location.z, tuple(ob.scale)
    ob.scale = (0, 0, 0)
    ob.keyframe_insert('scale', frame=start - 1)
    ob.scale = s
    ob.keyframe_insert('scale', frame=start)
    ob.location.z = z + drop
    ob.keyframe_insert('location', index=2, frame=start)
    ob.location.z = z
    ob.keyframe_insert('location', index=2, frame=start + per)
    ad = ob.animation_data
    for fc in anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
        for kp in fc.keyframe_points:
            if fc.data_path == 'scale':
                kp.interpolation = 'CONSTANT'
            else:
                kp.interpolation, kp.easing = 'CUBIC', 'EASE_OUT'


# ------------------------------------------------------------------------------------------------ sources
def load_set(name, only=None):
    """Append a set's objects from the snapshot .blend into a `stage` collection."""
    with bpy.data.libraries.load(os.path.join(SRC, name + '.blend')) as (src, dst):
        dst.objects = [n for n in src.objects if only is None or only(n)]
    st = bpy.data.collections.new('stage')
    bpy.context.scene.collection.children.link(st)
    obs = {}
    for o in dst.objects:
        st.objects.link(o)
        obs[o.name] = o
    bpy.context.view_layer.update()
    return obs


def worker(loc, face):
    """The scale figure, 1.75 m, feet at loc, looking towards a camera at azimuth `face` (degrees; 0 = on the -Y
    side).  It is a generated human figure (bts/src/worker.glb, not in the repository; any glTF figure will do), the
    one thing in these shots that is not built by script."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, 'worker.glb'))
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
def studio(radius, floor_z=0.0, key=(-0.62, -0.50, 0.60), rim=(0.50, 0.62, 0.60), fill=(0.60, -0.55, 0.58), spp=64, level=1.0, energy=(5.0, 4.5, 0.9)):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = spp
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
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
    # the floor: a glossy blue-grey pool under the piece that mirrors it and falls off
    # to black, so it meets the black backdrop with no horizon; beyond the pool plain black with no shine at all
    s = max(radius * 60.0, 400.0)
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
    nt.links.new(geo.outputs['Position'], ctr.inputs[0])
    nt.links.new(ctr.outputs[0], ln.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHERSTEP'
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = radius * 0.65, radius * 2.6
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
    FADE, CENTRE, FLOOR_Z = mr, ctr, floor_z   # the pool follows the camera's framing: keyed in camera()

    def sun(name, d, energy, color, angle):
        l = bpy.data.lights.new(name, 'SUN')
        l.energy, l.color, l.angle = energy * level, color, R(angle)
        o = bpy.data.objects.new(name, l)
        o.rotation_euler = V(d).to_track_quat('Z', 'Y').to_euler()   # a sun shines along its -Z: Z points at the sun
        sc.collection.objects.link(o)

    sun('key', key, energy[0], (1.0, 0.84, 0.68), 6.0)      # warm, low, front-left
    sun('rim', rim, energy[1], (0.60, 0.80, 1.0), 6.0)      # cool, from behind
    sun('fill', fill, energy[2], (0.85, 0.90, 1.0), 20.0)


def gauss(x, sigma):
    """Gaussian smoothing along axis 0 with the ends held (edge padding)."""
    k = int(3 * sigma)
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma) ** 2)
    w /= w.sum()
    x = np.asarray(x, dtype=float)
    pad = np.pad(x, [(k, k)] + [(0, 0)] * (x.ndim - 1), mode='edge')
    return np.stack([np.convolve(pad[:, i], w, mode='valid') for i in range(x.shape[1])], axis=1) if x.ndim > 1 else np.convolve(pad, w, mode='valid')


def camera(total, wk, az0, sweep, el0, el1, lens=40.0, pad=0.68, plan=None, zmin=0.35, pool=None, lead=0.5, sg=9.0, shift=0.035, pool_on=None):
    """One planned move, not a camera that chases the build: work out what has to be in frame at every frame, then
    fly a single smooth pull-back.  The framing radius only ever grows (in log space, so the zoom-out speed feels
    constant), and both it and the aim point are heavily smoothed.  The camera frames what will have landed `lead`
    seconds from now, smoothed over about twice that: the first big parts come down round the figure while the frame
    is still too tight for them, and the frame then opens to show how tall they are.  (Leading by
    two seconds leaves the figure alone in an empty frame when the first part is 60 m tall.)
    plan=dict(c1=, r1=, t0=, t1=): instead of fitting what is on stage, pull back from the figure to a framing of
    radius r1 about c1 between t0 and t1 seconds (for the street, which is looked into, not at)."""
    sc = bpy.context.scene
    cd = bpy.data.cameras.new('cam')
    cd.lens, cd.sensor_width = lens, 36.0
    cd.clip_start, cd.clip_end = 0.05, 200000.0
    cd.shift_y = shift        # the piece sits a little under the middle of the frame: the captions are at the top
    cam = bpy.data.objects.new('cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    half = math.atan(18.0 / lens * 9 / 16)   # vertical half angle: the tighter one at 16:9
    wp = np.array(wk.matrix_world.translation)
    wlo, whi = wp - np.array([0.5, 0.5, 0.0]), wp + np.array([0.5, 0.5, 1.9])
    wc = (wlo + whi) / 2
    frames = np.arange(1, total + 1)

    def angles(f):
        t = (f - 1) / (total - 1)
        return R(az0 + sweep * smoother(t) * 0.6 + sweep * t * 0.4), R(el0 + (el1 - el0) * smoother(t))

    if plan:
        t = np.clip((frames - 1 - plan['t0'] * FPS) / ((plan['t1'] - plan['t0']) * FPS), 0, 1)
        t = gauss(0.35 * np.array([smoother(x) for x in t]) + 0.65 * t, 10.0)
        r0 = float(np.linalg.norm(whi - wlo)) / 2
        rs = np.log(r0) + (np.log(plan['r1']) - np.log(r0)) * t
        cs = wc + (np.array(plan['c1'], float) - wc) * (np.exp(rs) - r0)[:, None] / (plan['r1'] - r0)
    else:
        S = np.concatenate([i[0] for i in ITEMS])
        LO = np.concatenate([i[1] for i in ITEMS])
        HI = np.concatenate([i[2] for i in ITEMS])
        o = np.argsort(S, kind='stable')
        S, LO, HI = S[o], np.minimum.accumulate(LO[o]), np.maximum.accumulate(HI[o])

        def needs(ahead):   # box of everything that has started by frame f + ahead (and the figure)
            i = np.searchsorted(S, frames + ahead, side='right')
            lo = np.where((i > 0)[:, None], np.minimum(wlo, LO[np.maximum(i - 1, 0)]), wlo)
            hi = np.where((i > 0)[:, None], np.maximum(whi, HI[np.maximum(i - 1, 0)]), whi)
            return lo, hi

        lo, hi = needs(int(round(lead * FPS)))
        cs = gauss(gauss((lo + hi) / 2, sg), sg)
        rs = np.maximum.accumulate(gauss(gauss(np.maximum.accumulate(np.log(np.linalg.norm(hi - lo, axis=1) / 2)), sg), sg))
        # the aim point may only leave the figure as fast as the frame opens
        off = cs - wc
        dist = np.maximum(np.linalg.norm(off, axis=1), 1e-6)
        # (tightly at first, so the figure stays in the opening frame; freely by the end, so the piece ends centred)
        allow = np.maximum(np.exp(rs) - 1.25, 0.0) * (0.5 + 0.5 * np.array([smoother((f - 1) / (total - 1) * 1.6) for f in frames]))
        cs = gauss(wc + off * np.minimum(1.0, allow / dist)[:, None], 5.0)
        # by the end everything on stage lies inside the framing sphere about the aim point
        lo, hi = needs(0)
        req = np.log(np.maximum(np.linalg.norm(np.maximum(np.abs(lo - cs), np.abs(hi - cs)), axis=1), 1e-3))
        rs = rs + max(0.0, float(req[-1] - rs[-1])) * np.array([smoother((f - 1) / (total - 1)) for f in frames])
    print('camera: radius', round(math.exp(rs[0]), 2), '->', round(math.exp(rs[-1]), 1))
    for f in frames:
        c_s, r_s = cs[f - 1], float(rs[f - 1])
        az, el = angles(f)
        d = math.exp(r_s) * pad / math.sin(half)
        p = V(c_s) + d * V((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
        p.z = max(p.z, FLOOR_Z + zmin)
        cam.location = p
        cam.rotation_euler = (V(c_s) - p).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=int(f))
        cam.keyframe_insert('rotation_euler', frame=int(f))
        pr = math.exp(r_s) if pool is None else max(math.exp(r_s), pool * smoother((math.exp(r_s) - math.exp(float(rs[0]))) / (math.exp(float(rs[-1])) - math.exp(float(rs[0])))))
        for name, k in (('From Min', 0.8), ('From Max', 3.2)):
            FADE.inputs[name].default_value = pr * k
            FADE.inputs[name].keyframe_insert('default_value', frame=int(f))
        CENTRE.inputs[1].default_value = (c_s[0], c_s[1], 0.0)
        CENTRE.inputs[1].keyframe_insert('default_value', frame=int(f))
    if pool_on:      # (first frame, last frame): the floor pool is dark until then and comes up between them.  For the
        # field, whose land spreads 100 m and more above the floor: with the pool lit the growing land hangs over its
        # own shadow; on black it reads as ground, and the pool comes up under the finished disc.
        for f, v in ((1, 0.0), (int(pool_on[0]), 0.0), (int(pool_on[1]), 1.0)):
            FADE.inputs['To Min'].default_value = v
            FADE.inputs['To Min'].keyframe_insert('default_value', frame=f)
    sc.frame_start, sc.frame_end = 1, total
    return cam


def finish(total, note=''):
    out = os.path.join(HERE, 'studio', SHOT + '.blend')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.context.scene.frame_set(1)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print('SAVED', out, 'frames', total, note)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def street_materials():
    """The street's materials, made by the very lines of build_street.py that make them."""
    import envkit as K
    src = open(os.path.join(SRC, 'build_street.py')).read()
    a, b = src.index('S = K.surface'), src.index('STYLES = {')
    exec(src[a:b], {'K': K})
    return K


def towers_materials():
    import envkit as K
    src = open(os.path.join(SRC, 'build_towers.py')).read()
    a, b = src.index('K.surface("mega_dark"'), src.index('# The flat below the towers')
    exec(src[a:b], {'K': K})
    return K


def follow(lo, hi, parents, lag=0.25):
    """Seconds at which small things (lamps) come on: with the nearest parent piece, as it reaches their height.
    parents: (lo, hi, t0, span) of each piece, built from the ground up."""
    c = (lo + hi) / 2
    best = np.full(len(c), np.inf)
    sec = np.zeros(len(c))
    for plo, phi, t0, span in parents:
        d = np.linalg.norm(np.maximum(np.maximum(plo[:2] - c[:, :2], c[:, :2] - phi[:2]), 0), axis=1)
        t = t0 + span * np.clip((c[:, 2] - plo[2]) / max(phi[2] - plo[2], 1e-6), 0, 1) + lag
        d = d + 1e-4 * math.sqrt(max((phi[0] - plo[0]) * (phi[1] - plo[1]), 1e-6))     # inside two footprints (a tower on the quay): the smaller one
        sec = np.where(d < best, t, sec)
        best = np.minimum(best, d)
    return sec


def lamps(ob, parents, lag=0.25, fit=False):
    """Schedule a mesh of lamp balls (megastructures.Lights) with follow()."""
    inv, lo, hi = parts(ob)
    start = np.round(frame_of(follow(lo, hi, parents, lag)))
    gn(ob, start[inv], 0.0, 4)
    if fit:
        register(start, lo, hi)
    return len(lo)


# ================================================================================================ shots
if SHOT == 'kit_street':
    # A piece of street front put together from modules.py: wall bays, piers, a cornice, then what hangs on walls,
    # then what stands on the ground.  Every module arrives part by part, in the order its function builds it.
    fresh()
    K = street_materials()
    import modules as M
    total = int(11.0 * FPS)
    DROP = (0.35, 4.0)
    st = bpy.data.collections.new('stage')
    bpy.context.scene.collection.children.link(st)
    wall = 'wall_stone'
    BW, G, FH, NF = 4.4, 6.0, 4.3, 3
    Hh = G + NF * FH
    seq = []   # (mesh, location, rz, seconds to arrive over)

    def add(me, x, y, z, rz=0.0, span=0.35):
        seq.append((me, (x, y, z), rz, span))

    cols = ('twin', 'grid', 'twin')
    for b in range(3):                       # storey by storey here, so the piece grows away from the figure
        add(M.bay(BW, G, ('arch', 'shutter', 'shop')[b], wall), b * BW, 0, 0, span=0.6)
    for f in range(NF):
        for b in range(3):
            add(M.bay(BW, FH, cols[b] if (b, f) != (1, 2) else 'louvre', wall), b * BW, 0, G + f * FH, span=0.4)
    for b in range(4):
        add(M.pier(Hh, .95, .45, 'stone', wall), b * BW, 0, 0, span=0.2)
    add(M.cornice(3 * BW, .95, 1.0, 'dentil', wall), 0, 0, Hh - .4, span=0.4)
    n_wall = len(seq)
    add(M.oriel(round(BW - .9, 2), FH, 2, wall), BW + .45, 0, G, span=0.5)
    add(M.fire_escape(3, FH), 2 * BW + .5, 0, G + .4, span=0.7)
    add(M.pipe_riser(round(Hh), 3, 2), BW * 1 - .1 + .55, 0, 0, span=0.4)
    add(M.duct(14, .7, .5, 1), .5 * BW + 1.4, 0, 0, span=0.3)
    add(M.canopy(round(BW - .5, 2), 2.2, 1), 2 * BW + .25, 0, 4.2, span=0.3)
    add(M.balcony(round(BW - 1.0, 2), 1.1, 2), .5, 0, G + 2 * FH + .5, span=0.3)
    add(M.sign_frame(4.5, 1.3, 1), 3 * BW, 0, 8.0, span=0.25)
    add(M.crossarm(), 0, 0, 15.5, span=0.3)
    add(M.ac_unit(1), 2.9, 0, G + FH + .15, span=0.2)
    add(M.vent_fan(.45, 1), 9.6, 0, 16.6, span=0.2)
    add(M.catwalk(6.0, 0), 4.6, 0, G + 2 * FH + .25, span=0.3)
    add(M.ladder(9.0, 0), 12.4, 0, 6.4, span=0.25)
    add(M.wall_lamp('lamp'), 2.2, 0, 4.2, span=0.12)
    add(M.floodlight('lamp', 0), 11.0, 0, 9.0, span=0.12)
    for i, (kind, x, z) in enumerate((('tube', 6.6, 12.5), ('globe', 1.2, 17.0), ('blade', 10.3, 13.2), ('tube_h', 3.6, 9.2))):
        add(M.practical(kind, 'prac_dim' if kind == 'blade' else 'prac'), x, 0, z, span=0.1)
    n_hung = len(seq)
    # the ground props, in a row in front
    y = -5.2
    add(M.transformer(0), 1.6, y + .6, 0, R(180), span=0.6)
    add(M.insulator_stack(2, 2), 4.2, y, 0, span=0.3)
    add(M.flanged_pipe(3.6), 5.4, y - .3, 0, span=0.3)
    add(M.junction_cabinet(), 7.6, y + .6, 0, span=0.2)
    add(M.dumpster(), 9.9, y + .6, 0, R(180), span=0.25)
    add(M.cable_reel(), 12.3, y, 0, .5, span=0.2)
    for i, (me, dx) in enumerate(((M.barrel('barrel'), 0), (M.barrel('barrel2'), .75), (M.crate(1.0, .8, .8, 1), 1.8), (M.gas_cylinder(), 2.7), (M.bollard(), 3.4))):
        add(me, 3.4 + dx, y - 2.3, 0, span=0.12)
    add(M.grate(), 9.2, y - 2.3, .01, span=0.15)
    add(M.manhole(), 10.8, y - 2.3, .01, span=0.12)
    nominal = sum(sp * (0.55 if i < n_wall else 0.8) for i, (_, _, _, sp) in enumerate(seq)) + 0.6
    kt = 7.2 / nominal            # the whole kit lands in about 8 s
    t = 0.5
    nparts = 0
    for i, (me, loc, rz, span) in enumerate(seq):
        span *= kt
        if i == n_wall:
            t += 0.3
        if i == n_hung:
            t += 0.3
        ob = bpy.data.objects.new(me.name, me.copy())
        ob.location, ob.rotation_euler = loc, (0, 0, rz)
        st.objects.link(ob)
        bpy.context.view_layer.update()
        s, lo, hi = by_parts(ob, t, span, per=10)
        nparts += len(lo)
        t += span * (0.55 if i < n_wall else 0.8)
    print('KIT_STREET pieces', len(seq), 'parts', nparts, 'ends at', round(t, 2), 'module functions', len([n for n in dir(M) if getattr(getattr(M, n), '__name__', '') == 'w']))
    wk = worker((1.3, -2.6, 0.0), -30)
    studio(12.0)
    camera(total, wk, az0=-30, sweep=52, el0=5, el1=12, pad=0.92)
    finish(total)

elif SHOT == 'kit_tower':
    # megastructures.py: one tower of the towers set (the taller column right of the near tower), which has every
    # kind of section: clad block, drum, cage, drum, cap, mast.  Each section's bars, decks, pipes and ladders in
    # the order megastructures.gantry() makes them, the lamps coming on as the steel reaches them.
    fresh()
    obs = load_set('towers', only=lambda n: n in ('tower_B', 'tower_lights'))
    tb, tl = obs['tower_B'], obs['tower_lights']
    B = np.array(tb.matrix_world.translation)
    tb.location = (0, 0, 0)
    bpy.context.view_layer.update()
    total = int(11.5 * FPS)
    DROP = (1.5, 14.0)
    s, lo, hi = by_parts(tb, 0.5, 7.4, per=12)
    w = world_co(tb)
    H = float(w[:, 2].max())
    # the lamps of the whole set are one mesh: keep those within this tower's footprint
    tl.location = tuple(-B)
    bpy.context.view_layer.update()
    inv, llo, lhi = parts(tl)
    c = (llo + lhi) / 2
    near = (np.abs(c[:, 0]) < 32) & (np.abs(c[:, 1]) < 32) & (c[:, 2] > 3)
    # a lamp comes on when the steel at its height has landed: the start frame of the first part at or above it
    zs = np.sort(lo[:, 2])
    order = np.argsort(lo[:, 2])
    cum = np.maximum.accumulate(s[order])
    lstart = np.where(near, cum[np.clip(np.searchsorted(zs, c[:, 2]), 0, len(zs) - 1)] + 8, 1e9)
    gn(tl, lstart[inv], 0.0, 4)
    print('KIT_TOWER parts', len(lo), 'lamps', int(near.sum()), 'height', round(H, 1))
    wk = worker((-22.0, -24.0, 0.0), -38)
    studio(110.0)
    camera(total, wk, az0=-38, sweep=64, el0=4, el1=9, pad=1.12, lead=0.6)      # a tall thin piece: the framing sphere has to fit the frame's height (pad 1), with room for the caption
    finish(total)

elif SHOT == 'car':
    # The car is its own asset (anymachine/spinner), linked into every shot.  Here its groups are appended from
    # the packed copy used for the finals and set down in turn: body, wheels, cabin, pods, doors, glass, lamps.
    fresh()
    with bpy.data.libraries.load(SPINNER) as (src, dst):
        dst.objects = list(src.objects)
    st = bpy.data.collections.new('stage')
    bpy.context.scene.collection.children.link(st)
    obs = {o.name: o for o in dst.objects if o is not None}
    for o in obs.values():
        st.objects.link(o)
    root = obs['spinner']
    root.rotation_euler = (0, 0, R(-22))    # it faces -Y at rest; turned to show its front quarter to the camera
    bpy.context.view_layer.update()
    total = int(7.5 * FPS)
    groups = (('body',), ('wheel_R', 'wheel_FR', 'wheel_FL'), ('interior', 'cabin_fit'), ('seats', 'screens', 'lever_L', 'lever_R', 'pedal_L', 'pedal_R'),
              ('pod_L', 'pod_R'), ('door_L', 'door_R'), ('body_glass', 'door_L_glass', 'door_R_glass'), ('lights',))
    from bpy_extras import anim_utils
    t = 0.5
    for g in groups:
        for i, n in enumerate(g):
            o = obs.get(n)
            if o is None:
                print('car: no object', n)
                continue
            s0 = int(round(frame_of(t + 0.08 * i)))
            o.delta_scale = (0, 0, 0)
            o.keyframe_insert('delta_scale', frame=s0 - 1)
            o.delta_scale = (1, 1, 1)
            o.keyframe_insert('delta_scale', frame=s0)
            if n != 'lights':
                pm = (o.parent.matrix_world.to_3x3().inverted() @ V((0, 0, 1.6))) if o.parent else V((0, 0, 1.6))
                o.delta_location = pm
                o.keyframe_insert('delta_location', frame=s0)
                o.delta_location = (0, 0, 0)
                o.keyframe_insert('delta_location', frame=s0 + 14)
            ad = o.animation_data
            for fc in anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
                for kp in fc.keyframe_points:
                    if fc.data_path == 'delta_scale':
                        kp.interpolation = 'CONSTANT'
                    else:
                        kp.interpolation, kp.easing = 'CUBIC', 'EASE_OUT'
        t += 0.62
    # lamp level for a dark studio: the lamps are an emissive mesh made for daylight (strength 180)
    for m in obs['lights'].data.materials:
        for n in m.node_tree.nodes:
            if n.bl_idname == 'ShaderNodeBsdfPrincipled':
                n.inputs['Emission Strength'].default_value *= 0.12
    w = np.concatenate([world_co(o) for o in obs.values() if o.type == 'MESH'])
    register(frame_of(0.5), w.min(axis=0), w.max(axis=0))
    print('CAR objects', len(obs), 'box', w.min(axis=0).round(2), w.max(axis=0).round(2), 'ends at', round(t, 2))
    wk = worker((-3.1, -0.9, 0.0), -38)
    studio(4.2, floor_z=float(w[:, 2].min()) - 0.002)
    wk.location.z = FLOOR_Z
    bpy.context.view_layer.update()
    camera(total, wk, az0=-38, sweep=76, el0=6, el1=13, pad=0.60)
    finish(total)

elif SHOT == 'street':
    # The street as build_street.py builds it: road, sidewalks, the left side building by building, the right side,
    # the far end, cables, dressing.  The build script itself is run here (from the snapshot) with envkit.obj
    # recording what it places and in which step.
    import envkit as K
    ORDER = []
    _obj = K.obj

    def obj(me, coll, *a, **k):
        o = _obj(me, coll, *a, **k)
        f, tag = sys._getframe(1), None
        while f is not None:
            n = f.f_code.co_name
            if n == 'building':
                tag = ('building', f.f_locals['side'], f.f_locals['y0'])
                break
            if n in ('road', 'sidewalks', 'cables', 'dressing'):
                tag = (n,)
                break
            f = f.f_back
        ORDER.append([o, tag])
        return o

    K.obj = obj
    src = open(os.path.join(SRC, 'build_street.py')).read().replace('json.dump(info', '(lambda *a, **k: None)(info')
    sys.argv.append('--dry')
    exec(compile(src, os.path.join(SRC, 'build_street.py'), 'exec'), {'__file__': os.path.join(SRC, 'build_street.py'), '__name__': 'build_street'})
    K.obj = _obj
    sc = bpy.context.scene
    level = sc['water_level']
    last = None
    for it in ORDER:           # pieces placed at the top level of the script belong to the building before them
        if it[1] is None:
            it[1] = ('far',) if it[0].name.startswith('viaduct') else last
        elif it[1][0] == 'building':
            last = it[1]
    total = int(14.0 * FPS)
    DROP = (0.6, 9.0)
    bpy.context.view_layer.update()
    steps = []
    for o, tag in ORDER:
        if not steps or steps[-1][0] != tag:
            steps.append((tag, []))
        steps[-1][1].append(o)
    nb = sum(1 for tag, _ in steps if tag[0] == 'building')
    print('STREET steps', [(t[0] if t[0] != 'building' else ('L' if t[1] < 0 else 'R') + str(int(t[2])), len(o)) for t, o in steps])
    # seconds: road 0 to 1.4, sidewalks 0.9 to 2.2, left side 2.0 to 6.2, right side 5.6 to 9.8, far end, cables, dressing
    T_BUILD = {-1: (1.6, 5.6), 1: (5.0, 9.0)}
    count = {-1: sum(1 for t, _ in steps if t[0] == 'building' and t[1] < 0), 1: sum(1 for t, _ in steps if t[0] == 'building' and t[1] > 0)}
    seen = {-1: 0, 1: 0}
    users = {}
    for o, _ in ORDER:
        users[o.data.name] = users.get(o.data.name, 0) + 1
    placed = 0
    for tag, obs_ in steps:
        if tag[0] == 'road':
            by_field(obs_[0], lambda w: 0.0 + 1.2 * np.clip((w[:, 1] + 14) / 434.0, 0, 1) ** 0.5, per=6, fit=False)
        elif tag[0] == 'sidewalks':
            for o in obs_:
                by_parts(o, 0.6, 1.2, per=8, key=lambda lo, hi: lo[:, 1], drop=0.6, fit=False)
        elif tag[0] == 'building':
            side = -1 if tag[1] < 0 else 1
            a, b = T_BUILD[side]
            dur = (b - a) / count[side]
            t0 = a + dur * seen[side]
            seen[side] += 1
            mass = [o for o in obs_ if o.name.startswith('mass_')]
            rest = [o for o in obs_ if not o.name.startswith('mass_')]
            for o in mass:                                  # the body the bays hang on goes up first
                by_parts(o, t0, 0.3, per=10, drop=6.0, fit=False)
            n = max(len(rest) - 1, 1)
            for i, o in enumerate(rest):
                if users[o.data.name] == 1 and len(o.data.vertices) > 400:      # one-off pieces (turret, stepped block, awning): part by part
                    by_parts(o, t0 + 0.2 + dur * 1.2 * i / n, 0.4, per=10, fit=False)
                else:
                    key_object(o, int(round(frame_of(t0 + 0.2 + dur * 1.25 * i / n))), per=10, drop=min(5.0, 1.5 + 0.02 * abs(o.location.y)))
                    placed += 1
        elif tag[0] == 'far':
            for o in obs_:
                by_parts(o, 8.9, 0.5, per=10, fit=False)
        elif tag[0] == 'cables':
            for o in obs_:
                by_parts(o, 9.2, 1.3, per=10, drop=3.0, fit=False)
        elif tag[0] == 'dressing':
            n = max(len(obs_) - 1, 1)
            for i, o in enumerate(obs_):
                key_object(o, int(round(frame_of(10.2 + 1.5 * i / n))), per=8, drop=1.2)
                placed += 1
    print('STREET objects', len(ORDER), 'keyed', placed, 'meshes', len(users))
    wk = worker((-1.2, 5.0, level + 0.01), 0)
    # a street 13 m wide between fronts 45 to 70 m tall: light only reaches the ground along the street's axis, so
    # the two main lights stand behind the camera a little to either side of it (each rakes the front across from it)
    # and the third comes down the street from the far end
    studio(60.0, floor_z=-0.32, key=(0.20, -0.74, 0.64), rim=(-0.20, -0.74, 0.64), fill=(-0.04, 0.84, 0.54), level=1.0, energy=(5.5, 5.0, 2.2))
    camera(total, wk, az0=-1.2, sweep=2.4, el0=4.0, el1=3.0, lens=30.0, pad=0.68, plan=dict(c1=(0.0, 62.0, 7.5), r1=40.0, t0=0.8, t1=11.0), zmin=1.2, pool=150.0, shift=0.0)
    finish(total)

elif SHOT == 'towers':
    # The towers set in the order of build_towers.py: the near tower, its second mast and arm, the column beside it,
    # the bridge between them, the quay with its lamps, the low plant, the stacks, the further towers, the far group.
    fresh()
    obs = load_set('towers', only=lambda n: n != 'water')
    total = int(12.0 * FPS)
    DROP = (2.0, 16.0)
    plan = [('tower_A', 0.5, 3.0), ('A_mast2', 3.2, 0.2), ('A_arm', 3.2, 0.5), ('tower_B', 3.4, 2.2), ('bridge', 5.4, 0.5), ('quay', 5.7, 0.5),
            ('plant_0', 6.0, 0.6), ('plant_1', 6.2, 0.5), ('plant_2', 6.4, 0.6), ('plant_3', 6.6, 0.5), ('stacks', 6.9, 0.6),
            ('tower_C', 7.1, 1.0), ('tower_D', 7.4, 1.0), ('tower_E', 7.7, 1.0), ('tower_F', 8.0, 1.0)] + [(f'far_{i}', 8.7 + 0.12 * i, 0.6) for i in range(8)]
    parents = []
    nparts = 0
    for name, t0, span in plan:
        o = obs[name]
        far = name.startswith('far_')
        s, lo, hi = by_parts(o, t0, span, per=12, fit=not far, key=(lambda lo, hi: lo[:, 0]) if name == 'quay' else None)
        nparts += len(lo)
        parents.append((lo.min(axis=0), hi.max(axis=0), t0, span))
    nl = lamps(obs['tower_lights'], parents, lag=0.3)
    print('TOWERS parts', nparts, 'lamps', nl)
    wk = worker((61.0 - 27.0, 1400.0 - 26.0, 0.0), -14)
    studio(260.0, key=(-0.70, -0.42, 0.58), rim=(0.45, 0.66, 0.60))
    camera(total, wk, az0=-14, sweep=30, el0=3.5, el1=8.5, pad=0.58, lead=0.8, pool=1300.0)      # the pool reaches the far group, or it stands on black and reads as floating
    finish(total)

elif SHOT in ('field', 'field_tower'):
    # The panel field in the order of build_field.py: the land, the rings of panels, then (field_tower) the tower.
    # Shown out to 2 km from the tower's foot; the land is cut there and given a wall down to the studio floor,
    # like a slice of ground on a table.  The set's far rings (to 10 km) and its far tower (25 km) are left out.
    fresh()
    obs = load_set('field', only=lambda n: n in ('ground', 'panels', 'tower') or n.startswith('foot_light'))
    g, pn, tw = obs['ground'], obs['panels'], obs['tower']
    TX, TY, RG = -113.0, 2620.0, 2000.0
    DROP = (1.0, 10.0)
    # the land: the build's grid, cut to a disc
    w = world_co(g)
    xs, ys = np.arange(-6000, 6001, 25.0), np.arange(-1500, 14501, 25.0)
    Z = w[:, 2].reshape(len(ys), len(xs))
    r = np.hypot(w[:, 0] - TX, w[:, 1] - TY)
    inside = (r <= RG).reshape(len(ys), len(xs))
    quad = inside[:-1, :-1] & inside[:-1, 1:] & inside[1:, 1:] & inside[1:, :-1]
    idx = np.arange(len(w)).reshape(len(ys), len(xs))
    jj, ii = np.nonzero(quad)
    faces = np.stack([idx[jj, ii], idx[jj, ii + 1], idx[jj + 1, ii + 1], idx[jj + 1, ii]], -1)
    used = np.unique(faces)
    remap = -np.ones(len(w), np.int64)
    remap[used] = np.arange(len(used))
    verts = w[used]
    faces = remap[faces]
    zfloor = float(verts[:, 2].min()) - 12.0
    # The wall: every edge that belongs to one quad only, dropped to the studio floor.  It stands only at the rim of
    # the finished disc.  (Tried and dropped: walls round every grid cell, so that the land is a solid block while
    # it spreads.  The floor is 12 m under the lowest point of 4 km of rolling land, so near the figure that block
    # is a cliff 100 m high, which is nothing in the set and filled the frame for three seconds.)
    e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 3]], faces[:, [3, 0]]])
    es = np.sort(e, axis=1)
    key_ = es[:, 0] * len(verts) + es[:, 1]
    u, first, cnt = np.unique(key_, return_index=True, return_counts=True)
    be = e[first[cnt == 1]]
    nv = len(verts)
    bv = np.unique(be)
    low = verts[bv].copy()
    low[:, 2] = zfloor
    lowi = -np.ones(nv, np.int64)
    lowi[bv] = nv + np.arange(len(bv))
    wall = np.stack([be[:, 1], be[:, 0], lowi[be[:, 0]], lowi[be[:, 1]]], -1)
    me = bpy.data.meshes.new('land')
    me.from_pydata(np.concatenate([verts, low]).tolist(), [], np.concatenate([faces, wall]).tolist())
    me.materials.append(g.data.materials[0])
    me.polygons.foreach_set('use_smooth', [True] * len(faces) + [False] * len(wall))
    me.update()
    st = bpy.data.collections['stage']
    land = bpy.data.objects.new('land', me)
    st.objects.link(land)
    bpy.data.objects.remove(g)
    bpy.context.view_layer.update()

    def ground_z(x, y):
        fx, fy = (x - xs[0]) / 25.0, (y - ys[0]) / 25.0
        i, j = int(fx), int(fy)
        a, b = fx - i, fy - j
        return float(Z[j, i] * (1 - a) * (1 - b) + Z[j, i + 1] * a * (1 - b) + Z[j + 1, i] * (1 - a) * b + Z[j + 1, i + 1] * a * b)

    # panels: one quad each, the four corners stored in four blocks
    pw = world_co(pn)
    kp = len(pw) // 4
    pc = pw.reshape(4, kp, 3).mean(axis=0)
    pr = np.hypot(pc[:, 0] - TX, pc[:, 1] - TY)
    near = pr <= RG - 60
    print('FIELD panels', kp, 'within', RG, 'm:', int(near.sum()))
    # in the black studio a mirror has nothing to mirror: the panels are given a pale dull face here so the light shows them
    pm = pn.data.materials[0]
    for n in pm.node_tree.nodes:
        if n.bl_idname == 'ShaderNodeBsdfPrincipled':
            n.inputs['Metallic'].default_value = 0.25
            for l in list(n.inputs['Roughness'].links):
                pm.node_tree.links.remove(l)
            n.inputs['Roughness'].default_value = 0.45
    lz = np.concatenate([verts[:, 2], low[:, 2]])
    lr = np.hypot(np.concatenate([verts[:, 0], low[:, 0]]) - TX, np.concatenate([verts[:, 1], low[:, 1]]) - TY)
    if SHOT == 'field':
        total = int(10.5 * FPS)
        # The land and the panels both spread outwards from the figure, each doubling of the distance in equal time,
        # so the frame opens at one steady speed from a person beside a 4 m panel to the whole 4 km.  The land is
        # laid half as far again as the panels have got.  (Build order is still land, then panels; within the
        # panels the order here is distance from the figure, not the script's ring by ring from the tower.)
        hx, hy = TX + 4.0, TY - 86.0
        hd = np.hypot(np.concatenate([verts[:, 0], low[:, 0]]) - hx, np.concatenate([verts[:, 1], low[:, 1]]) - hy)
        R0, R1, TS = 60.0, 2100.0, 6.0
        land_t = lambda d: 0.3 + TS * np.log(np.maximum(d, R0) / R0) / math.log(R1 / R0)
        t_done = float(land_t(R1)) + 0.1                                               # the land has reached the rim: the wall goes in
        t_land = np.where(np.arange(len(lz)) < nv, land_t(hd), t_done)
        gn(land, np.where(hd <= R0, 0.0, np.round(frame_of(t_land))), 0.0, 6)
        hdv = hd[:nv]
        for q in np.linspace(0.0, 1.0, 16):
            m = hdv <= R0 * (R1 / R0) ** q
            register(frame_of(0.3 + TS * q), verts[m].min(axis=0), verts[m].max(axis=0))
        pd = np.hypot(pc[:, 0] - hx, pc[:, 1] - hy)
        t_ring = np.where(near, np.maximum(land_t(pd * 1.5) + 0.15, 0.5), np.inf)
        print('FIELD land done at', round(float(land_t(R1)), 2), 's, panels at', round(float(t_ring[near].max()), 2), 's')
        gn(pn, np.tile(np.where(np.isfinite(t_ring), np.round(frame_of(np.where(np.isfinite(t_ring), t_ring, 0))), 1e9), 4), np.tile(np.clip(pd * 0.012, 1.5, 14.0), 4), 8)
        bpy.data.objects.remove(tw)
        for o in [o for n, o in obs.items() if n.startswith('foot_light')]:
            bpy.data.objects.remove(o)
        wk = worker((hx, hy, ground_z(hx, hy)), 8)
        studio(1500.0, floor_z=zfloor, key=(-0.72, -0.40, 0.42), rim=(0.34, 0.54, 0.77), fill=(0.60, -0.55, 0.58), level=1.3)      # the light from behind stands high: lower, the floor mirrors it into the lens as a white sheet
        camera(total, wk, az0=8, sweep=-26, el0=5, el1=24, pad=0.52, zmin=ground_z(hx, hy) - zfloor + 0.5, pool_on=(frame_of(t_done - 0.6), frame_of(t_done + 0.9)))
    else:
        total = int(7.5 * FPS)
        gn(land, 0.0, 0.0, 6)
        gn(pn, np.tile(np.where(near, 0.0, 1e9), 4), 0.0, 8)
        # the tower: one lathe, turned in ringed lengths; it goes up ring by ring
        tz = world_co(tw)
        Ht = float(tz[:, 2].max())
        by_field(tw, lambda w_: 0.5 + 4.0 * np.clip(w_[:, 2] / Ht, 0, 1), per=6, slabs=16)
        register(frame_of(4.8), [TX - 150, TY - 150, 0], [TX + 150, TY + 150, Ht])        # then a little more of the rings round it
        for n, o in obs.items():                                                         # the lamps at its foot come on last
            if n.startswith('foot_light'):
                e = o.data.energy
                o.data.energy = 0.0
                o.data.keyframe_insert('energy', frame=int(frame_of(4.4)))
                o.data.energy = e
                o.data.keyframe_insert('energy', frame=int(frame_of(5.3)))
        hx, hy = TX + 13.0, TY - 16.0
        wk = worker((hx, hy, ground_z(hx, hy)), -18)
        studio(220.0, floor_z=zfloor, key=(-0.72, -0.40, 0.42), rim=(0.34, 0.54, 0.77), fill=(0.60, -0.55, 0.58), level=2.0)      # the tower is near black: more light
        camera(total, wk, az0=-18, sweep=44, el0=4, el1=13, pad=0.74, zmin=ground_z(hx, hy) - zfloor + 0.5, pool=2600.0, lead=1.3)
    finish(total)

elif SHOT == 'city':
    # The city as far as build_city.py goes: twelve slab towers (a slab, offset volumes, banks of fins), the low
    # blocks between them, then the lamps.
    fresh()
    obs = load_set('city', only=lambda n: True)
    total = int(10.0 * FPS)
    DROP = (4.0, 60.0)
    names = ['left_near', 'left_back', 'left_far', 'top_centre', 'right_centre', 'right_near', 'right_back', 'far_a', 'far_b', 'far_c', 'edge_l', 'edge_r']
    parents = []
    nparts = 0
    for i, n in enumerate(names):
        t0 = 0.5 + 0.36 * i
        s, lo, hi = by_parts(obs[n], t0, 1.3, per=12, fit=not n.startswith('far_'))
        nparts += len(lo)
        parents.append((lo.min(axis=0), hi.max(axis=0), t0, 1.3))
    s, lo, hi = by_parts(obs['low_city'], 5.2, 1.0, per=10, fit=False, keep=lambda lo, hi: (hi[:, 0] - lo[:, 0]) < 2000)
    inv, llo, lhi = parts(obs['city_lights'])
    c = (llo + lhi) / 2
    rnd = np.random.default_rng(3)
    lsec = 5.9 + 1.2 * np.clip(c[:, 2] / 1100.0, 0, 1) + rnd.uniform(0, 0.25, len(c))
    gn(obs['city_lights'], np.round(frame_of(lsec))[inv], 0.0, 4)
    for o in obs.values():                       # the set's own big lamps (the glow from below) come up with the small ones
        if o.type == 'LIGHT':
            e = o.data.energy
            o.data.energy = 0.0
            o.data.keyframe_insert('energy', frame=int(frame_of(5.8)))
            o.data.energy = e
            o.data.keyframe_insert('energy', frame=int(frame_of(7.0)))
    print('CITY parts', nparts, 'low blocks', len(lo), 'lamps', len(llo))
    wk = worker((-210.0 - 20.0, 620.0 - 75.0 - 60.0, 0.0), -24)
    studio(1300.0, key=(-0.70, -0.45, 0.56), rim=(0.48, 0.64, 0.60))
    camera(total, wk, az0=-24, sweep=40, el0=3.0, el1=10.0, pad=0.76, shift=0.07)
    finish(total)

else:
    sys.exit(__doc__)
