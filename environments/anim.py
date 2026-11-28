# anim.py: the motion of each shot.  render_set.py calls setup() when it is given --frames; without --frames nothing
# here runs and the stills are what they were.
#   Every shot has a "still" frame at which the car and the camera stand exactly where the still picture has them
#   (all sways are zero there), so the shot passes through that layout.
#   towers, field: a chase.  The camera flies behind the car at nearly its speed; the car draws away slowly.
#   street:        both cars start up (lamps), their lift jets come on, they rise off the road, hang there, climb
#                  and fly down the street past the camera, which pans up after them and then comes back down.
#                  (A first version only rose, 5.8 m in 5.7 s, with the camera tilting 4 degrees: too little happens.)
# Motion is baked as one key per frame, linear between, with a frame to spare at each end for the motion blur.
import bpy, math, json, os
from mathutils import Vector as V

FPS = 24
SHOTS = {
    "towers": dict(frames=144, still=73, car="spinner", cam_speed=12.0, car_speed=14.5),
    "field": dict(frames=144, still=73, car="spinner", cam_speed=22.0, car_speed=24.5),
    "street": dict(frames=432, still=49, car="spinner_near", follower="spinner_far"),
}
# street, seconds from the first frame
T_BAY, T_POD, T_STILL, T_JETS, T_LIFT = .5, 1.0, 2.0, 2.3, 4.8
T_HOVER0, T_HOVER1, T_GO = 8.4, 9.5, 9.7           # it hangs from T_HOVER0 to T_HOVER1, then climbs and, from T_GO, flies forward
H_HOVER, H_CRUISE, T_CLIMB = 4.5, 9.5, 3.8         # metres above where it stood; seconds the second climb takes
JET_RAMP = 1.5                                     # seconds the jets take to come up to full
# Timing: the jets blow for 2.5 s before a car leaves the road, so the gas and steam have time to spread (the lift
# needs that anticipation; an earlier version lifted at 3.3 s and read as abrupt), the rise takes 3.6 s, the cars
# hang at 4.5 m and fly at about 9.5 m (earlier: 2.8 m and 5.8 m, too low to clear the smoke and the frame).
# Heading: a car keeps the heading it stands at, 15 degrees to the right of the street, while it lifts and hangs (an
# earlier version turned to face the camera while rising and flew straight over it, which looked staged).  It takes
# off along that heading, which carries it to the right of the camera, and comes round to the line of the street
# over its first TURN_OVER metres of flight, because the right-hand wall is 8 m away.
TURN_OVER, LET_GO = 18.0, 6.0                      # metres of flight over which it comes round; metres before the camera at which the camera stops following
GO_ACC, GO_VMAX = 3.0, 10.0                        # m/s2 and m/s down the street: the near car passes the camera 13.8 s in
CAM_LAG, CAM_MAX_UP = 0.0, 72.0                    # (the lag is the spring's now) it stops tilting at 72 degrees up
# The camera is held in the hand: it follows a little late, with give.  Its aim is pulled towards where it should
# look by a spring that is a little under-damped, so it starts late, catches up and runs a touch past; on top of that
# the hand wanders by a fraction of a degree and rolls a little.  The wander is zero at the still.
CAM_SPRING, CAM_DAMPING = 4.2, .62                 # rad/s, and the part of critical damping
CAM_WANDER, CAM_ROLL = .22, .35                    # degrees of aim and of roll, at most about twice this
# Before the jets the hand is nearly still, CAM_CALM of the wander (with the full wander from the first frame the
# opening looked shaky for no reason).  The wander comes in with the jets, and with it a rumble: a fast, small
# tremble of the aim, in proportion to how hard the jets blow and how near they are.
CAM_CALM = .12                                     # the part of the wander that is there before the jets come on
CAM_RUMBLE = .035                                  # degrees, with both cars' jets at full where the cars stand (24 m off); more as they come near, at most 2.5 times
# The far car does what the near one does, later, as if following it.  Its lamps come on only .3 s later, so that
# both cars are lit at the still; everything else is FOLLOW_LAG later.  When the first car has gone over, the camera
# comes down to the second and follows that one over too.
FOLLOW_LAG, FOLLOW_LAMPS = 1.0, .3
# The lift jets' openings under the belly, in the spinner's own axes (front -Y): centre of the underside, then the
# size across the car and along it.  Four of them, towards the sides: a thin pair at the front, a bigger, squarer
# pair at the back.  (Six equal pads of .32 by .40 m gave thick flat slabs of flame.  A first set of four, .11 by
# .52 m at the front and .36 by .40 at the back, was still too wide, and its front pair read as wide as the back
# pair from the side.)  They clear the keel and the belly ribs of spinner/build_spinner.py's belly() and stay inside
# the belly's edge; the spinner's belly has openings at the same rectangles.
PADS = [(sx * .62, -.83, .164, .09, .26) for sx in (-1, 1)] + [(sx * .50, .62, .164, .28, .32) for sx in (-1, 1)]


def _linear():
    try: bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    except Exception as e: print("anim: interpolation stays default:", e)


def _key(o, f, loc=None, rot=None):
    if loc is not None: o.location = loc; o.keyframe_insert("location", frame=f)
    if rot is not None: o.rotation_euler = rot; o.keyframe_insert("rotation_euler", frame=f)


def sstep(x):
    x = max(0.0, min(1.0, x)); return x * x * x * (x * (6 * x - 15) + 10)


def lift_height(t):
    """Height of the near car above where it stands, t seconds into the street shot: up, hang, up again, then creeping up."""
    h = H_HOVER * sstep((t - T_LIFT) / (T_HOVER0 - T_LIFT)) + (H_CRUISE - H_HOVER) * sstep((t - T_HOVER1) / T_CLIMB)
    return h + max(0.0, t - T_HOVER1 - T_CLIMB) * .12


def forward(t):
    """Metres flown down the street towards the camera."""
    u = t - T_GO
    if u <= 0: return 0.0
    tv = GO_VMAX / GO_ACC
    return .5 * GO_ACC * u * u if u < tv else .5 * GO_ACC * tv * tv + GO_VMAX * (u - tv)


def jet_power(t):
    """0 to 1: how hard the lift jets blow."""
    return max(0.0, min(1.0, (t - T_JETS) / JET_RAMP))


def lamp_level(t, t_on):
    """A lamp coming on: a flash, a dip, then up to full in half a second."""
    u = t - t_on
    if u < 0: return 0.0
    if u < .08: return 1.0
    if u < .2: return .12
    return min(1.0, .12 + .88 * (u - .2) / .45)


def chase(sc, shot, frames):
    """Camera and car fly on along +Y; the car a little faster.  The car sways slowly; the camera only travels."""
    car = sc.objects[shot["car"]]; cam = sc.camera; c0 = V(car.location); k0 = V(cam.location); r0 = tuple(car.rotation_euler); f0 = cam.data.dof.focus_distance
    for f in frames:
        t = (f - shot["still"]) / FPS
        sway = V((.35 * math.sin(t * .9), 0.0, .22 * math.sin(t * .62) + .08 * math.sin(t * 1.7)))
        _key(car, f, c0 + V((0, shot["car_speed"] * t, 0)) + sway, (r0[0] + math.radians(.5 * math.sin(t * .75)), r0[1] + math.radians(1.6 * math.sin(t * .9)), r0[2]))
        _key(cam, f, k0 + V((0, shot["cam_speed"] * t, 0)))
        if cam.data.dof.use_dof:
            cam.data.dof.focus_distance = f0 + (shot["car_speed"] - shot["cam_speed"]) * t; cam.data.dof.keyframe_insert("focus_distance", frame=f)


def own_lamps(coll, tag="starting"):
    """A second collection for the car that starts up: the same objects, but its lamps are its own copies with their
    own materials, so they can come on while the other car's stay lit.  Returns (collection, {kind: [emission sockets]})."""
    c = bpy.data.collections.new(coll.name + "_" + tag); socks = {"bay": [], "pod": [], "mesh": []}
    for o in coll.objects:
        lamp = o.name.split(".")[0] == "lights" or o.name.startswith(("lamp_pane_", "lamp_hot_"))
        if not lamp: c.objects.link(o); continue
        o2 = o.copy(); o2.data = o.data.copy() if o.name.startswith("lamp_") else o.data; c.objects.link(o2)
        kind = "mesh" if not o.name.startswith("lamp_") else ("bay" if "_bay_" in o.name else "pod")
        for slot in o2.material_slots:
            m = slot.material.copy(); slot.link = "OBJECT"; slot.material = m
            for n in m.node_tree.nodes:
                if n.bl_idname == "ShaderNodeEmission": socks[kind].append((n.inputs[1], n.inputs[1].default_value))
                elif n.bl_idname == "ShaderNodeBsdfPrincipled": socks[kind].append((n.inputs["Emission Strength"], n.inputs["Emission Strength"].default_value))
    return c, socks


def street(sc, shot, frames, coll):
    cam = sc.camera; k = V(cam.location); d0 = cam.rotation_euler.to_matrix() @ V((0, 0, -1))      # (not matrix_world: nothing has updated it yet)
    cars = []
    for name, lag, lamp_lag in ((shot["car"], 0.0, 0.0), (shot["follower"], FOLLOW_LAG, FOLLOW_LAMPS)):
        car = sc.objects[name]; c2, socks = own_lamps(coll, name); car.instance_collection = c2
        cars.append(dict(car=car, c0=V(car.location), r0=tuple(car.rotation_euler), socks=socks, lag=lag, lamp_lag=lamp_lag))
    lead, second = cars; aim0 = k + d0 * (lead["c0"] - k).dot(d0)                                # where the still's camera looks, at the near car's distance
    f0 = cam.data.dof.focus_distance; n0 = cam.data.dof.aperture_fstop; prev = cam.rotation_euler.copy()
    from mathutils import Matrix
    polar = lambda d: (math.atan2(d.x, d.y), math.asin(max(-1.0, min(1.0, d.z))))
    az, el = polar(d0); vaz = vel = 0.0; last_t = None

    # Each car's track over the ground once it flies: it leaves along its own heading and comes round to the street.
    step = .05
    for c in cars:
        h0 = c["r0"][2]; lat, along, x, y = [0.0], [0.0], 0.0, 0.0
        for i in range(int(90 / step)):
            h = h0 * (1 - sstep(i * step / TURN_OVER)); x += math.sin(h) * step; y += math.cos(h) * step; lat.append(x); along.append(y)
        c["lat"], c["along"] = lat, along
    line = lead["c0"].x + lead["lat"][-1]                                                      # the second car ends on the first one's line
    for c in cars: c["adjust"] = line - (c["c0"].x + c["lat"][-1])

    def pose(c, t):
        """A car, t seconds into the shot, without the jets' shake: (place, (pitch, roll, heading))."""
        t -= c["lag"]; c0, r0 = c["c0"], c["r0"]
        h = lift_height(t); u = max(0.0, t - T_LIFT); air = min(1.0, h / 1.2); go = sstep((t - T_GO) / 1.2); d = forward(t)
        i = min(len(c["lat"]) - 2, int(d / step)); w = d / step - i
        x = c0.x + c["lat"][i] * (1 - w) + c["lat"][i + 1] * w + c["adjust"] * sstep(d / 30.0) + .15 * air * math.sin(u * .8 + c["lag"]) * (1 - go)
        loc = V((x, c0.y - (c["along"][i] * (1 - w) + c["along"][i + 1] * w), c0.z + h + .04 * air * math.sin(u * 2.1 + c["lag"])))
        pitch = air * (2.2 + .5 * math.sin(u * 1.1)) * (1 - go) - 5.0 * go                  # nose a little up while it lifts, down to fly
        return loc, (r0[0] + math.radians(pitch), r0[1] + math.radians(air * 1.2 * math.sin(u * .9 + .5 + c["lag"])), r0[2] * (1 - sstep(d / TURN_OVER)))

    def aim(target):
        d = (target - k).normalized(); el = math.asin(max(-1.0, min(1.0, d.z)))
        if el > math.radians(CAM_MAX_UP):
            az = math.atan2(d.x, d.y); e = math.radians(CAM_MAX_UP); d = V((math.sin(az) * math.cos(e), math.cos(az) * math.cos(e), math.sin(e)))
        return d
    held = [None, None]; t_let = [None, None]

    for f in frames:
        t = (f - 1) / FPS
        for c in cars:
            tt = t - c["lag"]; h = lift_height(tt); p = jet_power(tt)
            shake = p * (1.0 if h < .05 else .3) * .004          # on the ground the jets shake it a little
            loc, rot = pose(c, t); _key(c["car"], f, loc + V((shake * math.sin(t * 61), shake * math.sin(t * 47 + 1), shake * math.sin(t * 53 + 2))), rot)
            for kind, t_on in (("bay", T_BAY), ("pod", T_POD), ("mesh", T_POD)):
                for s, full in c["socks"][kind]:
                    s.default_value = full * lamp_level(t - c["lamp_lag"], t_on); s.keyframe_insert("default_value", frame=f)
        # The camera pans with the near car: it looks where the still looks, moved by as much as the car has moved,
        # a little late, so the car keeps its place in the frame.  LET_GO metres before the car reaches it the
        # camera stops and the car leaves the frame, up and to the right.  Then the camera comes down to the
        # second car, in a second and a half, follows that one the same way and lets it go too.
        # The focus stays on the car it is following, and the lens closes as the car comes near so that the far
        # end of the street stays as soft as in the still and no softer.
        late1 = pose(lead, t - CAM_LAG)[0]; late2 = pose(second, t - CAM_LAG)[0]
        if held[0] is None:
            d1 = aim(aim0 + (late1 - lead["c0"]) * sstep((t - T_LIFT) / 1.2))
            if late1.y < k.y + LET_GO: held[0] = d1; t_let[0] = t
        else: d1 = held[0]
        if held[1] is None:
            d2 = aim(late2 + V((0, 0, .6)))
            if late2.y < k.y + LET_GO: held[1] = d2; t_let[1] = t
        else: d2 = held[1]
        w2 = 0.0 if t_let[0] is None else sstep((t - t_let[0] - .3) / 1.5)
        dd = d1.lerp(d2, w2).normalized()
        # The shot runs on until both cars have left the frame, and once the camera has let the second one go it
        # comes back down to the street.
        if t_let[1] is not None: dd = dd.lerp(d0, sstep((t - t_let[1] - .4) / 1.6)).normalized()
        taz, tel = polar(dd)
        if last_t is not None:                                # the spring, in eight small steps a frame
            for _ in range(8):
                h_ = (t - last_t) / 8
                vaz += (CAM_SPRING ** 2 * (taz - az) - 2 * CAM_DAMPING * CAM_SPRING * vaz) * h_; az += vaz * h_
                vel += (CAM_SPRING ** 2 * (tel - el) - 2 * CAM_DAMPING * CAM_SPRING * vel) * h_; el += vel * h_
        last_t = t; u = t - T_STILL; wa = math.radians(CAM_WANDER) * (CAM_CALM + (1 - CAM_CALM) * sstep((t - T_JETS) / JET_RAMP))
        near_ = sum(jet_power(t - c["lag"]) * min(2.5, 24.0 / max(1.0, (pose(c, t)[0] - k).length)) for c in cars) / 2
        ru = math.radians(CAM_RUMBLE) * near_
        a = az + wa * (math.sin(u * 1.9) + .6 * math.sin(u * 4.3 + 1.0) + .3 * math.sin(u * 9.1 + 2.0) - .6 * math.sin(1.0) - .3 * math.sin(2.0))
        e = el + wa * (math.sin(u * 2.3 + .5) + .6 * math.sin(u * 5.1 + 2.2) + .3 * math.sin(u * 8.3 + .7) - math.sin(.5) - .6 * math.sin(2.2) - .3 * math.sin(.7))
        roll = math.radians(CAM_ROLL) * (math.sin(u * 1.3) + .5 * math.sin(u * 3.7 + 1.4) - .5 * math.sin(1.4))
        a += ru * (math.sin(t * 52.0) + .6 * math.sin(t * 67.0 + 1.3)); e += ru * (math.sin(t * 58.0 + .7) + .6 * math.sin(t * 71.0 + 2.1))
        roll *= CAM_CALM + (1 - CAM_CALM) * sstep((t - T_JETS) / JET_RAMP)
        d = V((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
        prev = (d.to_track_quat("-Z", "Y").to_matrix() @ Matrix.Rotation(roll, 3, "Z")).to_euler("XYZ", prev); _key(cam, f, rot=tuple(prev))
        if cam.data.dof.use_dof:
            h = lift_height(t); near = (pose(lead, t)[0] + V((0, 0, .8)) - k).length; far = (pose(second, t)[0] + V((0, 0, .8)) - k).length
            dist = f0 if h <= .01 else max(3.0, min(f0 + 6, near * (1 - w2) + far * w2))
            cam.data.dof.focus_distance = dist; cam.data.dof.aperture_fstop = max(n0, min(8.0, n0 * f0 / dist))
            cam.data.dof.keyframe_insert("focus_distance", frame=f); cam.data.dof.keyframe_insert("aperture_fstop", frame=f)
    print("anim: street: first car let go at %s s, second at %s s; cars pass the camera %.1f m to its right" % (t_let[0], t_let[1], line - k.x), flush=True)
    return cars


def setup(SET, sc, coll, dump=None):
    """Bake the shot's motion.  Returns (first frame, last frame, still frame)."""
    shot = SHOTS[SET]; n = shot["frames"]; frames = range(0, n + 2); _linear()
    sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = n; cars = None
    if SET == "street": cars = street(sc, shot, frames, coll)
    else: chase(sc, shot, frames)
    if dump:                                   # where each car is at every frame and how hard its jets blow, for the simulation in Houdini
        out = []
        for c in (cars or [dict(car=sc.objects[shot["car"]], lag=0.0)]):
            rows = []
            for f in range(1, n + 1):
                sc.frame_set(f); rows.append(dict(frame=f, matrix=[list(r) for r in c["car"].matrix_world], power=jet_power((f - 1) / FPS - c["lag"]) if SET == "street" else 0.0))
            out.append(dict(name=c["car"].name, frames=rows))
        json.dump(dict(fps=FPS, pads=PADS, cars=out), open(dump, "w")); print("anim: wrote", dump)
    return 1, n, shot["still"]
