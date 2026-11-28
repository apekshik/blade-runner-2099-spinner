# shot_stage.py: the making-of's copy of ../render_set.py (as it was on 2026-11-27, when it made the finished
# stills), with switches that leave single steps of a shot out, so the steps can be shown one after another:
#   blender -b <set>.blend --python shot_stage.py -- <set> wide --stage <name> [--nohaze] [--nomist] [--nodof] [--spp 512]
#           --spinner <spinner_baked.blend> --out <dir>
#       one still, scene-linear, through the set's view transform and grade, no flare and no grain: <set>_<name>.png
#   blender -b <set>.blend --python shot_stage.py -- <set> wide --clay --arrive 1 60 [--spp 48] --spinner ... --out <dir>
#       the frame's camera in grey under a plain light, the car(s) flying to their marks: <set>_clay_####.png
#   blender -b <set>.blend --python shot_stage.py -- <set> wide --flat --stage flat [--ev 0.5] [--spp 256] --spinner ... --out <dir>
#       the same camera and the same plain light, but everything keeps its own materials (no haze, no depth of
#       field, no grade, no flare): the set "in solid form", <set>_flat.png
# Everything a set's look is made of (the dress_<set> functions and the tables above them) is unchanged from
# render_set.py; what differs is marked "making-of".
import bpy, sys, os, math, json
from mathutils import Vector as V, Matrix, Euler
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "src")]      # making-of: flare.py is beside this file on the farm, in bts/src here
import flare

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(k, d):
    return type(d)(A[A.index(k) + 1]) if k in A else d


SET = A[0] if A else "street"
VIEWS = [v for v in ("wide", "tall") if v in A] or ["wide", "tall"]
SPP = opt("--spp", 384); SCALE = opt("--scale", 100); FLAT = "--flat" in A; CLAY = "--clay" in A or FLAT; TAG = opt("--tag", "")
# making-of switches
STAGE = opt("--stage", ""); HAZE = not CLAY and "--nohaze" not in A; MIST = "--nomist" not in A; NODOF = "--nodof" in A
ARRIVE = (int(A[A.index("--arrive") + 1]), int(A[A.index("--arrive") + 2])) if "--arrive" in A else None
OUT = os.path.abspath(opt("--out", os.path.join(HERE, "renders")))
SPINNER = os.path.abspath(opt("--spinner", os.path.join(HERE, "..", "spinner", "spinner_baked.blend")))
FLARE = {}
for a in A:
    if "=" in a and not a.startswith("--"):
        k, v = a.split("="); FLARE[k] = tuple(float(x) for x in v.split(",")) if "," in v else float(v)

sc = bpy.context.scene


# ------------------------------------------------------------------ helpers
# Three things about the spinner are set per shot, none of them by touching its file.  Linked data cannot be edited,
# so each is a library override of one object carrying a local copy of its material, or an added lamp.
#   LAMP_GAIN   the lamps are one mesh, "lights", with an emission strength of 180; its notes say to raise that for
#               night shots.  The gain multiplies it.
#   LAMP_LIGHTS a glowing pane just in front of each front lamp, at the positions listed under "lamps" in
#               spinner_info.json (its notes suggest lights there), so the lamps read as the amber bars of the street
#               frame, throw their colour on the road and show in its wet patches.  The pane emits and is see-through,
#               so the LEDs behind it still show.  Radiance of the pod lamps' and of the engine-bay strips' panes.
#   PAINT       the body in the street shot is greyer and more matte than the spinner's own paint, as in the frame: the
#               painted groups' base colour is pulled towards grey and their roughness raised.
LAMP_GAIN = {"street": .2, "towers": 6.0, "city": 250.0, "field": .03}
LAMP_LIGHTS = {"street": dict(pod=2.4, bay=2.6, colour=dict(pod=(1.0, .34, .06), bay=(1.0, .12, .007)), rows=dict(pod=5, bay=6), gap=.32, hot=dict(pod=30.0)),      # the frame: outer lamps pale orange in five blocks, the middle pair thin and deep orange-red
               "field": dict(tail=1.8, colour=(1.0, .015, .003), hot=dict(tail=8.0), hot_colour=(1.0, .08, .03))}      # the frame's tail lamps are solid bars of deep red     # panes: radiance, colour; hot: a white point at the top of each bar
LAMP_TINT = {"street": (1.0, .3, .08), "towers": (1.0, 1.2, .8)}       # towers: the frame's tail lamps are orange-yellow at the core (measured in the test EXR at 76 m: 30, 19, 5 at five times green, so about 10, 1.3, .3 a unit of gain as built)               # the lamp mesh's own colour is multiplied by this (its LEDs render white otherwise)
GLASS_DUST = {"street": dict(mix=.75, colour=(.1, .095, .085))}     # the frame's windscreens are dull with dust
GLASS = ("body_glass", "door_L_glass", "door_R_glass")
# a warm light in the cabin: the frame (ref_11) shows two yellow patches through the rear glass, either side of the
# pilot's head.  Positions in the spinner's own axes (it faces -Y), watts, colour.
# (The model's roof is solid, so from behind and above that light barely shows.  The patches are therefore also put
# in as two small glowing panes at the front of the roof, facing back and up; they stand in for a glass roof with a
# lit cabin under it and are a guess at what the frame shows.)
CABIN = {"field": dict(at=((-.4, .15, 1.1), (.4, .15, 1.1)), energy=60.0, colour=(1.0, .5, .1),
                       panes=(((-.32, -.45, 1.52), (.24, .08)), ((.26, -.45, 1.52), (.24, .08))), pane_level=2.5)}
PAINT = {"street": dict(saturation=.3, grey=(.42, .44, .42), mix=.6, roughness=.6, metallic=.25),
         "field": dict(all=True, saturation=.7, grey=(.01, .009, .008), mix=.8, roughness=.6, metallic=0.0, specular=.12)}      # the car is darker in the frame, nearly a silhouette
PAINTED = ("body", "door_L", "door_R", "pod_L", "pod_R")


def _override(c, name):
    o = next((o for o in c.objects if o.name == name), None)
    if o is None: print("render_set: the spinner has no object called '%s'; left as it is" % name)
    return o.override_create(remap_local_usages=True) if o is not None and o.library is not None else o


def link_spinner(gain=1.0, lights=None, paint=None, tint=None, dust=None, cabin=None):
    with bpy.data.libraries.load(SPINNER, link=True) as (src, dst):
        dst.objects = list(src.objects)
    c = bpy.data.collections.new("spinner_lib")
    for o in dst.objects:
        if o is not None: c.objects.link(o)
    if abs(gain - 1.0) > 1e-6 or tint:
        ov = _override(c, "lights")
        if ov is not None:
            m = ov.material_slots[0].material.copy(); m.name = "lights_gain"
            for n in m.node_tree.nodes:
                if n.bl_idname != "ShaderNodeBsdfPrincipled": continue
                n.inputs["Emission Strength"].default_value *= gain
                if tint and n.inputs["Emission Color"].links:
                    mx = m.node_tree.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0; mx.inputs[7].default_value = (*tint, 1)
                    m.node_tree.links.new(n.inputs["Emission Color"].links[0].from_socket, mx.inputs[6]); m.node_tree.links.new(mx.outputs[2], n.inputs["Emission Color"])
            ov.material_slots[0].link = "OBJECT"; ov.material_slots[0].material = m
    for name in (([o.name for o in c.objects if o.type == "MESH" and o.name != "lights" and o.name not in GLASS] if paint.get("all") else PAINTED) if paint else ()):
        ov = _override(c, name)
        if ov is None: continue
        for slot in ov.material_slots:
            m = slot.material.copy(); m.name = slot.material.name + "_matte"; nt = m.node_tree
            b = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
            if b is None: continue
            if "specular" in paint:                               # a dull surface: no sheen of the sky on it
                for key in ("Specular IOR Level", "Coat Weight", "Sheen Weight"):
                    for l in list(b.inputs[key].links): nt.links.remove(l)
                    b.inputs[key].default_value = paint["specular"] if key.startswith("Spec") else 0.0
            if not b.inputs["Base Color"].links:
                c0 = b.inputs["Base Color"].default_value; b.inputs["Base Color"].default_value = tuple(c0[i] * (1 - paint["mix"]) + paint["grey"][i] * paint["mix"] for i in range(3)) + (1,)
                slot.link = "OBJECT"; slot.material = m; continue
            src_ = b.inputs["Base Color"].links[0].from_socket
            hs = nt.nodes.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = paint["saturation"]; nt.links.new(src_, hs.inputs["Color"])
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[0].default_value = paint["mix"]; mx.inputs[7].default_value = (*paint["grey"], 1)
            nt.links.new(hs.outputs[0], mx.inputs[6]); nt.links.new(mx.outputs[2], b.inputs["Base Color"])
            if b.inputs["Roughness"].links:                       # roughness = r0 + (1 - r0) * baked roughness
                r = nt.nodes.new("ShaderNodeMath"); r.operation = "MULTIPLY_ADD"; r.inputs[1].default_value = 1 - paint["roughness"]; r.inputs[2].default_value = paint["roughness"]
                nt.links.new(b.inputs["Roughness"].links[0].from_socket, r.inputs[0]); nt.links.new(r.outputs[0], b.inputs["Roughness"])
            if b.inputs["Metallic"].links:
                r = nt.nodes.new("ShaderNodeMath"); r.operation = "MULTIPLY"; r.inputs[1].default_value = paint["metallic"]
                nt.links.new(b.inputs["Metallic"].links[0].from_socket, r.inputs[0]); nt.links.new(r.outputs[0], b.inputs["Metallic"])
            slot.link = "OBJECT"; slot.material = m
    for name in (GLASS if dust else ()):                     # a film of dust over the glass: part of it scatters like a dull surface
        ov = _override(c, name)
        if ov is None: continue
        for slot in ov.material_slots:
            m = slot.material.copy(); m.name = slot.material.name + "_dusty"; nt = m.node_tree
            out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial" and n.inputs["Surface"].links), None)
            if out is None: continue
            d = nt.nodes.new("ShaderNodeBsdfDiffuse"); d.inputs["Color"].default_value = (*dust["colour"], 1)
            mx = nt.nodes.new("ShaderNodeMixShader"); mx.inputs[0].default_value = dust["mix"]
            nt.links.new(out.inputs["Surface"].links[0].from_socket, mx.inputs[1]); nt.links.new(d.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs["Surface"])
            slot.link = "OBJECT"; slot.material = m
    for i, at in enumerate(cabin["at"] if cabin else ()):
        l = bpy.data.lights.new(f"cabin_light_{i}", "POINT"); l.energy = cabin["energy"]; l.color = cabin["colour"]; l.shadow_soft_size = .06
        o = bpy.data.objects.new(f"cabin_light_{i}", l); o.location = at; c.objects.link(o)
    for i, (ctr, (w, h)) in enumerate(cabin.get("panes", ()) if cabin else ()):
        m = bpy.data.materials.new(f"cabin_pane_{i}"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (*cabin["colour"], 1); e.inputs[1].default_value = cabin["pane_level"]
        nt.links.new(e.outputs[0], out.inputs[0]); ctr = V(ctr); side = V((1, 0, 0)); up = V((0, -.5, .87))        # leaning back: seen from behind and above
        me = bpy.data.meshes.new(f"cabin_pane_{i}"); me.from_pydata([ctr - side * w / 2 - up * h / 2, ctr + side * w / 2 - up * h / 2, ctr + side * w / 2 + up * h / 2, ctr - side * w / 2 + up * h / 2], [], [(0, 1, 2, 3)])
        me.materials.append(m); c.objects.link(bpy.data.objects.new(f"cabin_pane_{i}", me))
    if lights:
        info = next((p for p in (os.path.join(os.path.dirname(SPINNER), "spinner_info.json"), os.path.join(HERE, "spinner_info.json")) if os.path.exists(p)), None)
        for name, L in (json.load(open(info))["lamps"].items() if info else ()):
            kind = name.split("_")[0]
            if kind not in lights: continue
            m = bpy.data.materials.new("lamp_pane_" + name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission"); t = nt.nodes.new("ShaderNodeBsdfTransparent"); a = nt.nodes.new("ShaderNodeAddShader")
            per = lambda key, d=None: (lights[key].get(kind, d) if isinstance(lights.get(key), dict) else lights.get(key, d))       # a value for all lamps, or one per kind
            cr, cg, cb = per("colour") or L["colour"]; e.inputs[0].default_value = (cr, cg, cb, 1); e.inputs[1].default_value = lights[kind]      # deeper than the listed colour: the frame's bars are orange-red
            nt.links.new(e.outputs[0], a.inputs[0]); nt.links.new(t.outputs[0], a.inputs[1]); nt.links.new(a.outputs[0], out.inputs[0])
            f = V(L["facing"]); up = V((0, 0, 1)); side = f.cross(up).normalized(); ctr = V(L["centre"]) + f * .035; w, h = L["size"][0] / 2, L["size"][1] / 2
            rows = int(per("rows", 1) or 1); gap = lights.get("gap", .3) if rows > 1 else 0.0; pitch = 2 * h / rows; vs, fs = [], []      # rows: the lamp is a stack of lit blocks with dark separators
            for r in range(rows):
                z0 = -h + pitch * (r + gap / 2); z1 = z0 + pitch * (1 - gap); k = len(vs)
                vs += [ctr - side * w + up * z0, ctr + side * w + up * z0, ctr + side * w + up * z1, ctr - side * w + up * z1]; fs.append((k, k + 1, k + 2, k + 3))
            me = bpy.data.meshes.new("lamp_pane_" + name); me.from_pydata(vs, [], fs)
            me.materials.append(m); c.objects.link(bpy.data.objects.new("lamp_pane_" + name, me))
            if per("hot"):                                    # the white-hot point at the top of the bar: what throws the streak
                mh = bpy.data.materials.new("lamp_hot_" + name); mh.use_nodes = True; nh = mh.node_tree; nh.nodes.clear()
                oh = nh.nodes.new("ShaderNodeOutputMaterial"); eh = nh.nodes.new("ShaderNodeEmission"); eh.inputs[0].default_value = (*lights.get("hot_colour", (1.0, .86, .7)), 1); eh.inputs[1].default_value = per("hot")
                nh.links.new(eh.outputs[0], oh.inputs[0]); top = ctr + f * .004 + up * (h - .02); ww = min(w * .7, .05)
                mq = bpy.data.meshes.new("lamp_hot_" + name); mq.from_pydata([top - side * ww - up * .014, top + side * ww - up * .014, top + side * ww + up * .014, top - side * ww + up * .014], [], [(0, 1, 2, 3)])
                mq.materials.append(mh); c.objects.link(bpy.data.objects.new("lamp_hot_" + name, mq))
    return c


def spinner(coll, name, loc, heading=0.0, pitch=0.0, roll=0.0):
    """One spinner.  It faces -Y at heading 0; heading turns the nose towards +X; pitch lifts the nose; roll banks it."""
    e = bpy.data.objects.new(name, None); e.instance_type = "COLLECTION"; e.instance_collection = coll; sc.collection.objects.link(e)
    e.location = loc; e.rotation_euler = Euler((math.radians(pitch), math.radians(roll), math.radians(heading)), "ZXY"); e.rotation_mode = "ZXY"
    e.rotation_euler = (math.radians(pitch), math.radians(roll), math.radians(heading))
    return e


def sun(az, el, energy, col, angle=4.0, glints=True):
    """az: degrees right of +Y where the sun stands; el: degrees above the horizon.  glints=False keeps the sun's
    disc out of mirror reflections (in a thick haze there is no disc to reflect; left in, every ripple of every
    puddle throws a flare)."""
    l = bpy.data.lights.new("sun", "SUN"); l.energy = energy; l.color = col; l.angle = math.radians(angle)
    o = bpy.data.objects.new("sun", l); sc.collection.objects.link(o)
    a, e = math.radians(az), math.radians(el); s = V((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    o.rotation_euler = (-s).to_track_quat("-Z", "Y").to_euler(); o.visible_glossy = glints; return o


def world(col, strength, top=None, band=.5):
    w = bpy.data.worlds.new("sky"); w.use_nodes = True; sc.world = w; nt = w.node_tree; bg = nt.nodes["Background"]
    bg.inputs[1].default_value = strength
    if top is None: bg.inputs[0].default_value = (*col, 1); return w
    tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); r = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sp.inputs[0]); nt.links.new(sp.outputs[2], r.inputs[0])
    r.color_ramp.elements[0].position = .0; r.color_ramp.elements[0].color = (*col, 1); r.color_ramp.elements[1].position = band; r.color_ramp.elements[1].color = (*top, 1)
    nt.links.new(r.outputs[0], bg.inputs[0]); return w


def world_ramp(stops, strength=1.0):
    """A sky that changes with height in several steps.  stops: (sine of the elevation, colour), from the horizon up."""
    w = bpy.data.worlds.new("sky"); w.use_nodes = True; sc.world = w; nt = w.node_tree; bg = nt.nodes["Background"]; bg.inputs[1].default_value = strength
    tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); r = nt.nodes.new("ShaderNodeValToRGB"); e = r.color_ramp.elements
    while len(e) < len(stops): e.new(.5)
    for el, (p, c) in zip(e, stops): el.position = p; el.color = (*c, 1)
    nt.links.new(tc.outputs["Generated"], sp.inputs[0]); nt.links.new(sp.outputs[2], r.inputs[0]); nt.links.new(r.outputs[0], bg.inputs[0]); return w


def world_split(seen, seen_strength, light, light_strength, top=None, band=.5, mirror=None):
    """A sky that is one thing to look at and another to be lit by: the camera sees `seen` (with `top` towards the
    zenith if given), mirror reflections see it at the strength `mirror` (default the same), diffuse surfaces and
    the haze are lit by `light`.  For frames whose sky is far brighter than the air in front of it."""
    w = bpy.data.worlds.new("sky"); w.use_nodes = True; sc.world = w; nt = w.node_tree; bg = nt.nodes["Background"]; out = nt.nodes["World Output"]
    bg.inputs[0].default_value = (*light, 1); bg.inputs[1].default_value = light_strength
    b2 = nt.nodes.new("ShaderNodeBackground"); b2.inputs[0].default_value = (*seen, 1); b2.inputs[1].default_value = seen_strength
    if top is not None:
        tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); r = nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(tc.outputs["Generated"], sp.inputs[0]); nt.links.new(sp.outputs[2], r.inputs[0])
        r.color_ramp.elements[0].position = .0; r.color_ramp.elements[0].color = (*seen, 1); r.color_ramp.elements[1].position = band; r.color_ramp.elements[1].color = (*top, 1)
        nt.links.new(r.outputs[0], b2.inputs[0])
    lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; mix = nt.nodes.new("ShaderNodeMixShader")
    if mirror is not None:                                    # strength = seen_strength for the camera, mirror for reflections
        ms = nt.nodes.new("ShaderNodeMix"); ms.data_type = "FLOAT"; ms.inputs[2].default_value = mirror; ms.inputs[3].default_value = seen_strength
        nt.links.new(lp.outputs["Is Camera Ray"], ms.inputs[0]); nt.links.new(ms.outputs[0], b2.inputs[1])
    nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); nt.links.new(lp.outputs["Is Glossy Ray"], mx.inputs[1])
    nt.links.new(mx.outputs[0], mix.inputs[0]); nt.links.new(bg.outputs[0], mix.inputs[1]); nt.links.new(b2.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    return w


def haze_box(lo, hi, density, col, aniso=.6, name="haze", glow=None):
    """glow: (colour, strength), light the air gives off by itself; stands in for a mist that is paler than what lights it."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = density; v.inputs["Anisotropy"].default_value = aniso; v.inputs["Color"].default_value = (*col, 1)
    if glow: v.inputs["Emission Color"].default_value = (*glow[0], 1); v.inputs["Emission Strength"].default_value = glow[1]
    nt.links.new(v.outputs[0], o.inputs["Volume"])
    me = bpy.data.meshes.new(name); (x0, y0, z0), (x1, y1, z1) = lo, hi
    vs = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    me.from_pydata(vs, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.materials.append(m)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); ob.visible_shadow = True; return ob


def haze_ball(centre, radius, density, col, aniso=.3, name="haze_ball"):
    """Haze that is thickest at a point and gone at a radius, for light to glow in round its source.  (A plain box of
    haze shows as a box.)"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); v = nt.nodes.new("ShaderNodeVolumePrincipled"); g = nt.nodes.new("ShaderNodeNewGeometry")
    d = nt.nodes.new("ShaderNodeVectorMath"); d.operation = "DISTANCE"; d.inputs[1].default_value = centre; nt.links.new(g.outputs["Position"], d.inputs[0])
    f = nt.nodes.new("ShaderNodeMath"); f.operation = "MULTIPLY_ADD"; f.inputs[1].default_value = -1.0 / radius; f.inputs[2].default_value = 1.0; f.use_clamp = True; nt.links.new(d.outputs["Value"], f.inputs[0])
    q = nt.nodes.new("ShaderNodeMath"); q.operation = "MULTIPLY"; nt.links.new(f.outputs[0], q.inputs[0]); nt.links.new(f.outputs[0], q.inputs[1])
    k = nt.nodes.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = density; nt.links.new(q.outputs[0], k.inputs[0])
    nt.links.new(k.outputs[0], v.inputs["Density"]); v.inputs["Anisotropy"].default_value = aniso; v.inputs["Color"].default_value = (*col, 1); nt.links.new(v.outputs[0], o.inputs["Volume"])
    me = bpy.data.meshes.new(name); (x0, y0, z0), (x1, y1, z1) = [c - radius for c in centre], [c + radius for c in centre]
    vs = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    me.from_pydata(vs, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.materials.append(m)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob


def camera(pos, yaw, pitch, vfov, roll=0.0, far=20000, focus=None, fstop=None):
    """yaw: degrees right of +Y; pitch: degrees up; vfov: vertical field of view of the frame, the same for both views.
    focus, fstop: depth of field (the frames' backgrounds are a little out of focus).  The sensor is
    24 mm high, so what is far off blurs to a disc lens^2 / (fstop * focus) across, as a part of 24 mm of frame height."""
    c = bpy.data.cameras.new("cam"); o = bpy.data.objects.new("cam", c); sc.collection.objects.link(o); sc.camera = o
    c.sensor_fit = "VERTICAL"; c.sensor_height = 24.0; c.lens = 12.0 / math.tan(math.radians(vfov) / 2); c.clip_start = .1; c.clip_end = far
    if focus and fstop and not CLAY and not NODOF: c.dof.use_dof = True; c.dof.focus_distance = focus; c.dof.aperture_fstop = fstop
    a, e = math.radians(yaw), math.radians(pitch); d = V((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    o.location = pos; q = d.to_track_quat("-Z", "Y"); o.rotation_euler = (q.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, "Z")).to_euler(); return o


# ------------------------------------------------------------------ the sets
def dress_street(coll):
    """ref_9: looking down the street from 2.1 m up, the near spinner's nose 22 m away, a second one behind it to the right."""
    lv = sc.get("water_level", -.01)
    spinner(coll, "spinner_near", (-.45 - 2.65 * math.sin(math.radians(15)), 22 + 2.65 * math.cos(math.radians(15)), lv + .012), 15)
    spinner(coll, "spinner_far", (1.6 - 2.65 * math.sin(math.radians(13)), 35 + 2.65 * math.cos(math.radians(13)), lv + .012), 13)
    # Levels: a white card in this daylight is about 1, the level the spinner's lamps were made for (an LED dot is 30,
    # a white-hot one 180, a whole lamp seen from a distance about 10).  The sun stands beyond the far end of the
    # street, a little to the left, so the left wall is in shadow and the right one is raked.
    # In the frame the sky at the end of the street is far brighter than the air in the street: walls 100 m off are
    # still dark and green, while what is 300 m off has gone pale.  So the sky is its own thing (cream, seen by the
    # camera and mirrored in the wet road), the air in the street is lit by a weaker sun and a dim blue-green ambient,
    # and the haze is as thick as the frame's fall-off says: three quarters of a wall's contrast left at 100 m.
    # (A smaller, stronger sun over a weaker ambient, so the shadows hold.  The road mirrors the sky at under half its
    # strength, or the whole road goes as bright as the sky.  The frame is not one orange: its sky is cream going to white
    # overhead, its shadows are blue-green and its wet road takes the cool upper sky near the camera and the cream
    # horizon far off.  So the sky pales and cools towards the zenith, the sun and the haze are less orange, and
    # the ambient is stronger and bluer.)
    sun(-4.0, 32.0, 19.0, (1.0, .72, .42), 2.5, glints=False)
    world_split((1.0, .84, .6), 5.0, (.3, .6, .72), .6, top=(1.0, .9, .82), band=.45, mirror=1.0)
    if HAZE: haze_box((-70, -80, -2), (70, 560, 80), .0019, (1.0, .83, .68), .72)    # a layer 80 m deep: the sun still gets in
    camera((-1.2, 0, 2.1), 1.30, 2.34, 24.6, focus=24.5, fstop=1.0)       # sharp on the near spinner; the far end of the street blurs to a disc 10 px across in the upright view
    return dict(view=dict(view_transform="AgX", look="AgX - High Contrast", exposure=-.55), grade=dict(gain=(.98, .99, 1.04), lift=(.004, .008, .01)),
                flare=dict(threshold=8.0, streak_whiteness=1.0, streak=1.2, tint=(.35, .6, 2.2), length=.35, thickness=.003, glow=1.1, glow_threshold=.5, glow_size=.012, veil=.02, grain=.07))


def dress_towers(coll):
    """ref_10: the spinner from behind, 76 m ahead, level, its rear square to the camera, flying over the flat towards the towers."""
    # (Second pass.  Rear width 2.2 m is 211 px of the crop's 1080 in the frame: 76 m at this lens.  Its middle is
    # 159 px left of centre and 320 px below it: 1.66 m left, 0.6 m above the camera.)
    spinner(coll, "spinner", (-1.66, 76.0, 24.7), 180.0)
    sun(-110.0, 35.0, 10.0, (1.0, .6, .3), 8.0, glints=False)  # from the left and a little behind the camera: the towers' near and left faces are lit
    # the sky as the camera sees it; mirrored in the flat at a quarter of that, or the whole flat goes orange (the
    # frame's is near black and green)
    world_split((1.0, .27, .04), 2.1, (.85, .22, .04), 1.7, top=(.5, .09, .015), band=.6, mirror=.03)
    if HAZE:
        # (Thick smoke over a dark ground.  The air is thick, but its floor is 34 m up,
        # over the camera's 25 m: every ray to the ground stays under it, so the ground is seen dark through clear
        # air, as in the frame, where the picture turns from orange to near black at the horizon.)
        haze_box((-9000, -600, 34), (9000, 14000, 1200), .0008, (1.0, .95, .9), .5)
        # A thinner slab under it, down to 16 m: a ray just under the horizon runs a long way through it and one
        # steeper hardly at all, so the orange fades into the dark ground instead of stopping at a line.
        haze_box((-9001, -601, 16), (9001, 14001, 34.5), .0004, (1.0, .95, .9), .5, "haze_low")
        # Mist lying on the flat: three boxes one inside the other, their densities adding up (boxes stacked face
        # to face left a line across the ground).  None reaches the camera: the frame's near ground is clear and
        # dark, and the mist thickens and deepens with distance until the towers' feet are gone in it.  A ray to
        # the ground enters each box through its front face low down, so the mist comes in gradually.  The mist
        # gives off a little blue-green light of its own, which stands in for whatever makes the frame's mist
        # paler and cooler than its sky.
        for i, (y0, z1, dens) in enumerate(((450, 10, .003), (700, 24, .003), (950, 52, .0026)) if MIST else ()):
            haze_box((-9000 - i, y0, -1 - i * .1), (9000 + i, 14000 + i, z1), dens, (.2, .33, .37), .3, f"mist_{i}", glow=((.2, .5, .5), dens * .05))      # dark, blue-green: the frame's mist is darker than its sky
    camera((0, 0, 25.0), 0.0, 2.98, 15.0, focus=76.0, fstop=1.4)          # sharp on the spinner; the towers' lights become discs about 6 px across in the upright view
    return dict(view=dict(view_transform="AgX", look="AgX - Medium High Contrast", exposure=-.75), grade=dict(gain=(1.12, .9, .74), lift=(.0, .006, .005)),
                flare=dict(threshold=12.0, streak=.5, length=.5, thickness=.003, glow=1.0, glow_threshold=1.0, glow_size=.005, grain=.05))


def dress_city(coll):
    """ref_12: night between the slab towers; two spinners about 350 m off, seen from behind and to one side, flying to the right."""
    spinner(coll, "spinner_a", (-15.4, 358.0, 353.3), 125.0)
    spinner(coll, "spinner_b", (17.7, 328.0, 352.3), 125.0)
    world((.004, .008, .012), 1.0)
    # the fog is a deck below the camera (its top at 330 m; the spinners fly over it at 353 m), lit from inside by the
    # lamps in city.blend; above it the air is clear and the towers are lit only from below
    if HAZE:
        haze_box((-4000, -300, -50), (4000, 6000, 330), .0012, (1.0, 1.0, 1.0), .45)
        haze_box((-4000, -300, 330), (4000, 6000, 520), .00025, (1.0, 1.0, 1.0), .45, "haze_thin")      # thinning out above the deck
    camera((0, 0, 400.0), 0.0, -6.0, 24.0)
    return dict(views=["wide"], view=dict(view_transform="AgX", look="AgX - Medium High Contrast", exposure=1.5), grade=dict(gain=(1.08, .98, .9), lift=(.004, .002, .0)),
                flare=dict(threshold=12.0, streak=.6, length=.4, octaves=4, glow=1.0, glow_threshold=2.0, glow_size=.004))


def dress_field(coll):
    """ref_11: dusk; the spinner from behind and above, 38 m ahead, over the field of panels; the tower 2.6 km off.
    A very dark picture.  The sunset is red and is only a
    band along the horizon, which the top edge of the frame just reaches; above it the sky is dim and grey-blue, and
    that dim sky is what the panels mirror (pale glints) and what lights the black ground.  The far land goes into
    red haze, so there is no horizon line."""
    spinner(coll, "spinner", (0.2, 37.7, 194.6), 180.0, pitch=0.0)
    world_ramp(((0.0, (.22, .014, .003)), (.012, (.5, .03, .005)), (.03, (.3, .03, .01)), (.06, (.2, .18, .18)), (.2, (.3, .32, .36)), (1.0, (.2, .22, .28))), 1.4)      # the band is brightest a little above the horizon and no brighter at it than the haze, so no line shows
    sun(-6.0, 2.2, .6, (1.0, .16, .03), 3.0, glints=False)
    if HAZE:
        # the far land goes into red haze: the haze gives off the sunset's red by itself (half the horizon's level
        # where it is deep), so there is no line where the land ends
        # (The far land, its panels and the far tower show in the frame.  Thin air
        # and half the sun in it: the land beyond the tower is seen, and goes into the red only near the horizon.)
        haze_box((-40000, -2000, -150), (40000, 90000, 1500), .00006, (1.0, .34, .14), .6, glow=((1.0, .06, .01), .00006 * .2))
        haze_ball((-113.0, 2620.0, 20.0), 170.0, .006, (1.0, .7, .45))      # the air round the tower's foot, for its lights to glow in
    camera((0, 0, 200.0), 0.0, -8.77, 20.0, far=200000, focus=38.0, fstop=1.6)        # the land and the far tower beyond 20 km were being cut off (the steps in the red band)
    return dict(view=dict(view_transform="AgX", look="AgX - Medium High Contrast", exposure=-1.2), grade=dict(gain=(1.0, .95, .85), lift=(.003, .002, .001)),
                flare=dict(threshold=2.6, streak=.5, length=.3, thickness=.003, glow=2.4, glow_threshold=.8, glow_size=.01, grain=.08))      # the threshold sits over the roof panes (2.5): only the tail lamps' cores streak, thin and red


SETS = {"street": dress_street, "towers": dress_towers, "city": dress_city, "field": dress_field}

# ------------------------------------------------------------------ render
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
try:
    pr.compute_device_type = "OPTIX"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
except Exception as e:
    print("gpu off", e)
cy = sc.cycles; cy.samples = SPP; cy.use_denoising = True; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .01
cy.max_bounces = 8; cy.diffuse_bounces = 3; cy.glossy_bounces = 4; cy.transmission_bounces = 8; cy.volume_bounces = 2; cy.transparent_max_bounces = 8
cy.sample_clamp_direct = 0.0; cy.sample_clamp_indirect = 8.0; cy.caustics_reflective = False; cy.caustics_refractive = False
sc.render.film_transparent = False; sc.render.use_compositing = False; sc.render.resolution_percentage = SCALE

coll = link_spinner(opt("--gain", LAMP_GAIN.get(SET, 1.0)), LAMP_LIGHTS.get(SET), PAINT.get(SET), LAMP_TINT.get(SET), GLASS_DUST.get(SET), CABIN.get(SET))
look = SETS[SET](coll)
look["flare"].update(FLARE)
VIEWS = [v for v in VIEWS if v in look.get("views", VIEWS)]
# ------------------------------------------------------------------ making-of: the steps
os.makedirs(OUT, exist_ok=True)
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
if CLAY:
    m = bpy.data.materials.new("clay"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.6, .6, .6, 1); b.inputs["Roughness"].default_value = .8
    if FLAT: pass                                     # making-of: the plain light only, the materials stay
    elif "--darkcar" in A:
        # the car in a darker grey than the set, so it can be seen arriving when it is 30 px long (the city).  No
        # view-layer override then: the set's own objects get the grey material slot by slot (in memory only), and the
        # linked car's objects are library-overridden and given the dark one, the way link_spinner does its paint.
        dk = bpy.data.materials.new("clay_car"); dk.use_nodes = True
        d = dk.node_tree.nodes["Principled BSDF"]; d.inputs["Base Color"].default_value = (.07, .07, .075, 1); d.inputs["Roughness"].default_value = .6
        for o in sc.objects:
            if o.type == "MESH" and o.library is None:
                for slot in o.material_slots: slot.material = m
        for name in [o.name for o in coll.objects if o.type == "MESH"]:
            ov = _override(coll, name)
            if ov is None: continue
            for slot in ov.material_slots: slot.link = "OBJECT"; slot.material = dk
    else:
        bpy.context.view_layer.material_override = m
    # a plain light for the grey view: the sets' own light is part of what the later steps add (and the field's and
    # the city's would leave grey geometry nearly black).  Sun: degrees right of +Y, degrees up.
    CLAY_SUN = {"street": (-168.0, 44.0), "towers": (-110.0, 35.0), "field": (-62.0, 13.0), "city": (-52.0, 38.0)}
    for o in sc.objects:
        if o.type == "LIGHT": o.hide_render = True
    w = bpy.data.worlds.new("clay_sky"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .57, .6, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .55; sc.world = w
    l = bpy.data.lights.new("clay_sun", "SUN"); l.energy = 2.6; l.angle = math.radians(3.0); o = bpy.data.objects.new("clay_sun", l); sc.collection.objects.link(o)
    a, e = (math.radians(x) for x in CLAY_SUN[SET]); o.rotation_euler = (-V((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))).to_track_quat("-Z", "Y").to_euler()
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "None"; sc.view_settings.exposure = opt("--ev", 0.0); sc.render.image_settings.file_format = "PNG"; sc.render.use_persistent_data = True      # only the car moves between frames
    cars = sorted((o for o in sc.objects if o.instance_type == "COLLECTION" and o.instance_collection == coll), key=lambda o: o.location.y)
    if ARRIVE:
        # where each car comes from (added to its mark), and when: it flies in and settles on its mark (ease out)
        FROM = {"street": [((1.0, 16.0, 7.0), 1, 40), ((-1.0, 20.0, 9.0), 12, 52)], "towers": [((0.0, -68.0, -1.3), 1, 46)],
                "field": [((0.0, -34.0, 3.4), 1, 46)], "city": [((-150.0, -105.0, 14.0), 1, 44), ((-150.0, -105.0, 14.0), 10, 54)]}[SET]
        for car, (d, f0, f1) in zip(cars, FROM):
            end = car.location.copy()
            for f in range(f0, f1 + 1):
                u = 1 - (1 - (f - f0) / (f1 - f0)) ** 3; car.location = end + V(d) * (1 - u); car.keyframe_insert("location", frame=f)
        for f in range(ARRIVE[0], ARRIVE[1] + 1, opt("--step", 1)):
            sc.frame_set(f); sc.render.filepath = os.path.join(OUT, f"{SET}_clay_{f:04d}.png"); bpy.ops.render.render(write_still=True); print("WROTE", sc.render.filepath, flush=True)
    else:
        if "--nocar" in A:
            for car in cars: car.hide_render = True
        sc.render.filepath = os.path.join(OUT, f"{SET}_{STAGE or 'clay'}.png"); bpy.ops.render.render(write_still=True); print("WROTE", sc.render.filepath, flush=True)
    sys.exit(0)
sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_depth = "16"; sc.render.image_settings.exr_codec = "ZIP"
exr = os.path.join(OUT, f"{SET}_{STAGE}.exr"); sc.render.filepath = exr
bpy.ops.render.render(write_still=True); print("WROTE", exr, flush=True)
png = os.path.join(OUT, f"{SET}_{STAGE}.png")
ok = flare.comp(exr, png, look["view"], look.get("grade"), streak=0.0, glow=0.0); print("WROTE" if ok else "NO IMAGE", png, flush=True)
