"""prep_car.py: the car for the making-of, with every vertex knowing which part of the build script made it.

  blender -b --factory-startup --python prep_car.py      -> farm_bundle/car.blend, parts.json, prep.log lines on stdout

Needs three folders that are not in the repository (see NOTES.md, "What has to be put in place first"): src/ (a frozen
copy of the car's build scripts), work/spinner_baked.blend (the baked car) and farm_bundle/textures/ (its texture maps).

1. Runs the snapshot of the build chain in src/ (build_spinner.py as it is, up to and including K.finish) with two
   hooks: Kit._obj notes for every part the function that made it (hull, doors, windshield, engine, pods, roofgear,
   tail, belly, interior), the line of interior.py and the fittings.py function it came through; hs._join writes that
   part number on the part's vertices before the parts are joined into their groups.  Nothing is changed in what is
   built; nothing is saved from this build.
2. Appends the baked car (work/spinner_baked.blend, a copy of spinner/spinner_baked.blend) and gives each of its
   vertices the part number of the nearest vertex of the same group in the fresh build (the two are the same meshes;
   the distance is printed).  Also stored: mir (1 on the mirrored right-hand copy of a part), isl (loose piece),
   cabin (1 on what interior.py built), rest_p (where the vertex is with the car at rest).
3. Saves the baked car with those attributes as farm_bundle/car.blend, its images pointing at //textures/.
"""
import json
import os
import sys
import types

sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import kdtree

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'src')
sys.path.insert(0, SRC)
FN = ('hull', 'doors', 'windshield', 'engine', 'pods', 'roofgear', 'tail', 'belly')
PARTS = {}      # pid -> dict
SEQ = [0]


def _patch(spk):
    orig = spk.Kit._obj

    def _obj(s, bm, name, mat, detail=False, xf=None):
        o = orig(s, bm, name, mat, detail, xf)
        f = sys._getframe(1)
        fn, iline, fit, sub = '', 0, '', ''
        while f is not None:
            fname, cn = os.path.basename(f.f_code.co_filename), f.f_code.co_name
            if fname == 'build_spinner.py' and cn in FN:
                fn = cn
            elif fname == 'interior.py':
                if cn == 'build':
                    fn, iline = 'interior', f.f_lineno
                elif cn in ('stick', 'pedal'):
                    sub = cn
            elif fname == 'fittings.py' and cn not in ('T', 'RX', 'RY', 'RZ', 'thread', '<lambda>'):
                fit = cn          # walking outwards: the last one seen is the outermost fittings.py function, the fitting itself
            f = f.f_back
        o['pid'] = SEQ[0]
        PARTS[SEQ[0]] = dict(name=name, mat=mat, fn=fn, iline=iline, fit=fit, sub=sub)
        SEQ[0] += 1
        return o
    spk.Kit._obj = _obj


src = open(os.path.join(SRC, 'build_spinner.py')).read()
assert 'importlib.reload(spk)' in src
src = src.replace('importlib.reload(spk)', 'importlib.reload(spk); _patch(spk)', 1)
a, b = src.index('ORIENT = {}'), src.index('import materials')
mod = types.ModuleType('build_spinner_bts')
mod.__file__ = os.path.join(SRC, 'build_spinner.py')
mod._patch = _patch
sys.modules['build_spinner_bts'] = mod
sys.argv = sys.argv[:1] + ['--']
exec(compile(src[:a], mod.__file__, 'exec'), mod.__dict__)
K = mod.K
n_written = len(K.parts)
import hs

_join = hs._join


def join(objs, name):
    for o in objs:
        me = o.data
        n = len(me.vertices)
        mir = 1 if o.name.endswith('.R') else 0
        for nm, val in (('part', int(o['pid'])), ('mir', mir)):
            at = me.attributes.new(nm, 'INT', 'POINT')
            at.data.foreach_set('value', [val] * n)
        PARTS[int(o['pid'])].setdefault('grp', []).append(name)
    return _join(objs, name)


hs._join = join
exec(compile('\n' * src[:a].count('\n') + src[a:b], mod.__file__, 'exec'), mod.__dict__)
objs = mod.objs
print('BUILT parts written', n_written, 'after mirroring', len(K.parts), 'groups', len(objs), 'FASTENERS', dict(getattr(K, 'fasteners', {})), flush=True)
for g, o in objs.items():
    o.name = 'B_' + g

with bpy.data.libraries.load(os.path.join(HERE, 'work', 'spinner_baked.blend')) as (s_, d_):
    d_.objects = list(s_.objects)
baked = {o.name: o for o in d_.objects if o is not None}
for o in baked.values():
    bpy.context.scene.collection.objects.link(o)
bpy.context.view_layer.update()


def get(me, name, n=1, dtype=np.float32, key='value'):
    a = np.empty(len(me.vertices) * n, dtype)
    me.attributes[name].data.foreach_get(key, a)
    return a.reshape(-1, n) if n > 1 else a


def co(me):
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


def islands(me):
    n = len(me.vertices)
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


table = []
tris_all = 0
for g, bo in objs.items():
    ko = baked[g]
    bm_, km = bo.data, ko.data
    bc, kc = co(bm_), co(km)
    part_b, mir_b, cab_b = get(bm_, 'part', dtype=np.int32), get(bm_, 'mir', dtype=np.int32), get(bm_, 'cabin')
    kd = kdtree.KDTree(len(bc))
    for i, p in enumerate(bc):
        kd.insert(p, i)
    kd.balance()
    idx = np.empty(len(kc), np.int64)
    dist = np.empty(len(kc))
    for i, p in enumerate(kc):
        _, j, d = kd.find(p)
        idx[i], dist[i] = j, d
    part, mir, cab = part_b[idx], mir_b[idx], cab_b[idx]
    isl = islands(km)
    m = np.array(ko.matrix_world)
    w = kc.astype(float) @ m[:3, :3].T + m[:3, 3]
    for nm, typ, arr, key in (('part', 'INT', part, 'value'), ('mir', 'INT', mir, 'value'), ('isl', 'INT', isl.astype(np.int32), 'value'), ('cabin', 'FLOAT', cab, 'value'),
                              ('rest_p', 'FLOAT_VECTOR', w.astype(np.float32).ravel(), 'vector')):
        at = km.attributes.get(nm) or km.attributes.new(nm, typ, 'POINT')
        at.data.foreach_set(key, np.ascontiguousarray(arr))
    km.calc_loop_triangles()
    tris_all += len(km.loop_triangles)
    print('GROUP', g, 'verts built', len(bc), 'baked', len(kc), 'tris', len(km.loop_triangles), 'max dist %.2e' % dist.max(), 'loose pieces', int(isl.max()) + 1, flush=True)
    key_ = part.astype(np.int64) * 2 + mir
    for k in np.unique(key_):
        sel = key_ == k
        pid = int(k // 2)
        p = PARTS[pid]
        table.append(dict(obj=g, pid=pid, mir=int(k % 2), name=p['name'], mat=p['mat'], fn=p['fn'], iline=p['iline'], fit=p['fit'], sub=p['sub'],
                          verts=int(sel.sum()), pieces=int(len(np.unique(isl[sel]))), lo=[round(float(x), 4) for x in w[sel].min(0)], hi=[round(float(x), 4) for x in w[sel].max(0)]))
for o in list(objs.values()):
    bpy.data.objects.remove(o)
for me in [m_ for m_ in bpy.data.meshes if m_.users == 0]:
    bpy.data.meshes.remove(me)
for mt in [m_ for m_ in bpy.data.materials if m_.users == 0]:
    bpy.data.materials.remove(mt)
out = os.path.join(HERE, 'farm_bundle', 'car.blend')
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
have = set(os.listdir(os.path.join(HERE, 'farm_bundle', 'textures')))
for im in bpy.data.images:
    if im.source == 'FILE':
        bn = os.path.basename(im.filepath.replace('\\', '/'))
        if bn not in have:
            print('MISSING TEXTURE', bn)
        im.filepath = '//textures/' + bn
bpy.ops.wm.save_mainfile()
info = dict(parts_written=n_written, parts_after_mirroring=len(K.parts), triangles=tris_all, fasteners=dict(getattr(K, 'fasteners', {})), table=table)
json.dump(info, open(os.path.join(HERE, 'parts.json'), 'w'), indent=0)
by = {}
for t in table:
    by.setdefault(t['fn'], [0, 0])
    by[t['fn']][0] += 1
    by[t['fn']][1] += t['pieces']
print('TABLE rows', len(table), 'triangles', tris_all, 'by function (rows, loose pieces)', by)
print('SAVED', out)
