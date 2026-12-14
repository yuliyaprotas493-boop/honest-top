# Honest Top demo video - Blender segments A (hook+boards), B (six cohorts), C (closing)
# Usage: blender -b --python scene.py -- <A|B|C> <start_frame> <end_frame> <outdir>
# Eevee 1080p TAA1 emission materials + bloom glare, JPEG sequence, 24fps.
# Animation driven by frame_change_pre handler; t = (frame-1)/24 seconds, segment-local.
import bpy, math, random, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SEG = argv[0]; F0 = int(argv[1]); F1 = int(argv[2]); OUT = argv[3]
FPS = 24.0

# ---- data (verified against data/trend.json 2026-12-12) ----
# (launch, n, dead, zero, inflation_pp)
COHORTS = [
    ("12-06", 76, 50, 29, 12922.2),
    ("12-07", 122, 93, 81, 70781.8),
    ("12-08", 118, 102, 89, 214965.3),
    ("12-09", 117, 96, 79, 13690.3),
    ("12-10", 125, 98, 82, 644787.5),
    ("12-11", 126, 96, 76, 1180195.2),
]
TOP10_MEAN = 1180095.2
INFLATION = 1180195.2

GOLD = (1.0, 0.62, 0.18)
DARK = (0.10, 0.10, 0.12)
WHITE = (1.0, 0.97, 0.9)

def clamp01(x): return max(0.0, min(1.0, x))
def ss(a, b, t):  # smoothstep between a..b
    x = clamp01((t - a) / (b - a)) if b > a else (1.0 if t >= b else 0.0)
    return x * x * (3 - 2 * x)
def ease_out(x): return 1 - (1 - clamp01(x)) ** 3
def lerp(a, b, x): return a + (b - a) * x
def lerp3(a, b, x): return (lerp(a[0], b[0], x), lerp(a[1], b[1], x), lerp(a[2], b[2], x))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def emit_mat(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    return m

def set_emit(ob, color, strength):
    em = ob.data.materials[0].node_tree.nodes["Emission"]
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength

# ground + world
bpy.ops.mesh.primitive_plane_add(size=220)
ground = bpy.context.active_object
ground.data.materials.append(emit_mat("ground", (0.012, 0.012, 0.018), 1.0))
world = bpy.data.worlds.new("w"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.005, 0.005, 0.01, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6

def make_coin(x, y, z, radius=0.32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=0.09, location=(x, y, z))
    ob = bpy.context.active_object
    ob.data.materials.append(emit_mat("c", GOLD, 2.2))
    return ob

def make_text(body, loc, size, color=(1, 1, 1), strength=1.6):
    bpy.ops.object.text_add(location=loc, rotation=(math.radians(90), 0, 0))
    ob = bpy.context.active_object
    ob.data.align_x = 'CENTER'; ob.data.align_y = 'CENTER'
    ob.data.size = size; ob.data.body = body
    ob.data.extrude = 0.01
    ob.data.materials.append(emit_mat("t", color, strength))
    return ob

def make_box(loc, scale, color, strength):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    ob = bpy.context.active_object
    ob.scale = scale
    ob.data.materials.append(emit_mat("b", color, strength))
    return ob

# camera
bpy.ops.object.camera_add()
cam = bpy.context.active_object; scene.camera = cam; cam.data.lens = 35
cam.data.clip_end = 400

def cam_at(keys, t):
    if t <= keys[0][0]:
        pos, tgt = keys[0][1], keys[0][2]
    elif t >= keys[-1][0]:
        pos, tgt = keys[-1][1], keys[-1][2]
    else:
        for i in range(len(keys) - 1):
            if keys[i][0] <= t <= keys[i + 1][0]:
                x = ss(keys[i][0], keys[i + 1][0], t)
                pos = lerp3(keys[i][1], keys[i + 1][1], x)
                tgt = lerp3(keys[i][2], keys[i + 1][2], x)
                break
    cam.location = pos
    direction = Vector(tgt) - Vector(pos)
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

# ================= SEGMENT A: hook + boards (0-48.2s, 126 coins) =================
def build_A():
    random.seed(11)
    cols, rows, sp = 14, 9, 0.85
    positions = [((c - (cols - 1) / 2) * sp, (r - (rows - 1) / 2) * sp) for r in range(rows) for c in range(cols)]
    # roles: top10 front-center, alive 20, dead-nonzero 20, zero 76
    order = list(range(126)); random.shuffle(order)
    roles = {}
    front = [i for i, (x, y) in enumerate(positions) if y < -1.5 and abs(x) < 3.2]
    random.shuffle(front)
    top10 = front[:10]
    rest = [i for i in order if i not in top10]
    for i in top10: roles[i] = 'top'
    for i in rest[:20]: roles[i] = 'alive'
    for i in rest[20:40]: roles[i] = 'dead'
    for i in rest[40:]: roles[i] = 'zero'
    hero = top10[0]
    coins = []
    for i, (x, y) in enumerate(positions):
        ob = make_coin(x, y, 0.05)
        d = math.hypot(x, y)
        coins.append({'ob': ob, 'x': x, 'y': y, 'role': roles[i], 'dist': d,
                      'wave': d / 6.5})  # 0..~1 wave delay factor
    odo = make_text("", (0, -4.0, 1.35), 1.0, (1.0, 0.78, 0.35), 1.9)
    odo_sub = make_text("top ten, one day", (0, -4.0, 0.45), 0.4, (0.75, 0.75, 0.8), 1.2)
    med = make_text("-100.0%", (0, 4.9, 2.3), 1.05, (0.85, 0.9, 1.0), 1.7)
    med_sub = make_text("median token", (0, 4.9, 1.35), 0.4, (0.7, 0.72, 0.8), 1.2)
    cnt = make_text("", (0, -4.6, 1.5), 1.1, (1, 1, 1), 1.8)
    deadpct = make_text("76.2% dead", (0, -4.6, 1.5), 1.1, (0.9, 0.92, 1.0), 1.8)
    infl = make_text("1,180,195.2", (0, -5.2, 1.9), 1.15, (1.0, 0.78, 0.35), 2.0)
    infl_sub = make_text("headline inflation, percentage points", (0, -5.2, 0.75), 0.4, (0.75, 0.75, 0.8), 1.2)
    line = make_box((0, 0, 0.32), (7.5, 0.035, 0.035), (0.75, 0.85, 1.0), 1.8)
    texts = [odo, odo_sub, med, med_sub, cnt, deadpct, infl, infl_sub, line]
    CAM = [
        (0.0, (0, -12.5, 4.0), (0, -1, 1.0)),
        (7.5, (0, -13.5, 4.8), (0, -1, 0.9)),
        (9.5, (0, -19, 10.5), (0, 0.5, 0)),
        (13.4, (3.5, -16, 8.5), (0, 0, 0.3)),
        (18.0, (-4, -15, 8), (0, 0, 0.3)),
        (22.6, (0, -17, 9.5), (0, 0, 0.2)),
        (27.1, (5, -14, 7), (0, 0, 0.2)),
        (32.4, (0, -16, 8.5), (0, 0, 0.4)),
        (40.6, (0, -15, 7.5), (0, 0, 0.6)),
        (48.2, (0, -21, 12), (0, 0.5, 0)),
    ]
    def fade(ob, a, b, t, base_s, color):
        x = ss(a, b, t)
        set_emit(ob, color, base_s * x)
        ob.scale = (max(x, 0.0001),) * 3
    def handler(sc):
        t = (sc.frame_current - 1) / FPS
        cam_at(CAM, t)
        global_fade = 1.0 - 0.35 * ss(47.6, 48.2, t)
        for c in coins:
            ob, role = c['ob'], c['role']
            is_top = role == 'top'
            alive_final = role in ('top', 'alive')
            # base state timeline
            if c['ob'] is coins[hero]['ob']:
                pass
            # scale / z / emission by phase
            scale = 1.0; z = 0.05; col = GOLD if alive_final else DARK
            strength = 2.2 if alive_final else 1.0
            # phase 0-7.5: only hero visible, center stage
            hero_i = hero
            idx = coins.index(c) if False else None
            # (index lookup avoided: role+pos check below via flag)
            if c.get('hero'):
                x = ss(0.0, 0.8, t)
                hx = lerp(0, c['x'], ss(7.5, 9.3, t)); hy = lerp(0, c['y'], ss(7.5, 9.3, t))
                hz = lerp(1.6, 0.05, ss(7.5, 9.3, t)) + 0.25 * math.sin(t * 1.6) * (1 - ss(7.5, 9.3, t))
                ob.location = (hx, hy, hz)
                ob.rotation_euler = (math.radians(70) * (1 - ss(7.5, 9.3, t)), 0, t * 1.9 * (1 - ss(7.5, 9.3, t)))
                scale = 2.6 * x * (1 - 0.62 * ss(7.5, 9.3, t))
                col, strength = GOLD, 2.6
                # after landing, hero behaves like top10
                if t > 9.3:
                    scale = 1.0; ob.rotation_euler = (0, 0, 0); ob.location = (c['x'], c['y'], 0.05)
            else:
                ob.location = (c['x'], c['y'], 0.05)
                if t < 7.5:
                    scale = 0.0001
                else:
                    scale = ss(7.5, 8.6, t)  # reveal on pull-back
            # 13.4-15.6 survivors only: top rise, others sink+dark
            x = ss(13.4, 14.6, t) * (1 - ss(15.6, 17.0, t))
            if is_top:
                z += 1.35 * x; strength += 0.9 * x
            elif t >= 13.4:
                z -= 0.18 * x
                col = lerp3(col, DARK, x); strength = lerp(strength, 0.7, x)
            # 18.0-22.6 birth flash: all gold
            xb = ss(18.0, 18.7, t)
            if t >= 18.0:
                col = lerp3(col, GOLD, xb); strength = lerp(strength, 2.4, xb)
                flash = math.exp(-((t - 18.7) ** 2) / 0.08)
                strength += 1.6 * flash
            # 22.6-27.1 wave extinguish the 96 dead
            if not alive_final:
                xd = ss(22.6 + c['wave'] * 2.6, 23.4 + c['wave'] * 2.6, t)
                col = lerp3(col, DARK, xd); strength = lerp(strength, 1.0, xd)
                scale *= 1 - 0.3 * xd
            # 27.1-32.4 zero coins sink
            if role == 'zero':
                xz = ss(27.1 + c['wave'] * 2.0, 29.6 + c['wave'] * 2.0, t)
                z -= 0.55 * xz; scale *= 1 - 0.35 * xz
            # 32.4-48.2 top ten rise and glow
            if is_top:
                xr = ss(32.4, 34.2, t)
                z += 1.7 * xr; strength += 1.3 * xr
            if not c.get('hero') or t > 9.3:
                ob.location = (c['x'], c['y'], z)
            ob.scale = (max(scale, 0.0001), max(scale, 0.0001), 1.0)
            set_emit(ob, col, strength * global_fade)
        # odometer: 0.8-6.3 roll, hold, fade 7.5-8.2; again 32.8-38.3, fade 40.2-40.8
        def odo_val(t0):
            return TOP10_MEAN * ease_out((t - t0) / 5.5)
        if t < 20:
            odo.data.body = f"+{odo_val(0.8):,.1f}%"
            vis = ss(0.8, 1.4, t) * (1 - ss(7.5, 8.2, t))
        else:
            odo.data.body = f"+{odo_val(32.8):,.1f}%"
            vis = ss(32.8, 33.4, t) * (1 - ss(40.2, 40.8, t))
        set_emit(odo, (1.0, 0.78, 0.35), 1.9 * vis * global_fade)
        odo.scale = (max(vis, 0.0001),) * 3
        set_emit(odo_sub, (0.75, 0.75, 0.8), 1.2 * vis * global_fade)
        odo_sub.scale = (max(vis, 0.0001),) * 3
        # median text: 8.2-13.2 and 27.4-32.2
        vis = max(ss(8.2, 8.8, t) * (1 - ss(12.6, 13.2, t)),
                  ss(27.4, 28.0, t) * (1 - ss(31.6, 32.2, t)))
        set_emit(med, (0.85, 0.9, 1.0), 1.7 * vis * global_fade); med.scale = (max(vis, 0.0001),) * 3
        set_emit(med_sub, (0.7, 0.72, 0.8), 1.2 * vis * global_fade); med_sub.scale = (max(vis, 0.0001),) * 3
        # median line sweep 27.1-32.4
        xl = ss(27.1, 28.0, t) * (1 - ss(31.8, 32.4, t))
        line.scale = (7.5 * max(xl, 0.0001), 0.035, 0.035)
        set_emit(line, (0.75, 0.85, 1.0), 1.8 * xl * global_fade)
        # count 126: 18.2-22.4
        cnt.data.body = f"{round(126 * ease_out((t - 18.2) / 1.6))} pools"
        vis = ss(18.2, 18.8, t) * (1 - ss(21.8, 22.4, t))
        set_emit(cnt, (1, 1, 1), 1.8 * vis * global_fade); cnt.scale = (max(vis, 0.0001),) * 3
        # 76.2% dead: 25.6-32.2
        vis = ss(25.6, 26.4, t) * (1 - ss(31.6, 32.2, t))
        set_emit(deadpct, (0.9, 0.92, 1.0), 1.8 * vis * global_fade); deadpct.scale = (max(vis, 0.0001),) * 3
        # inflation lockup 40.6-48.2
        vis = ss(40.6, 41.4, t)
        set_emit(infl, (1.0, 0.78, 0.35), 2.0 * vis * global_fade); infl.scale = (max(vis, 0.0001),) * 3
        set_emit(infl_sub, (0.75, 0.75, 0.8), 1.2 * vis * global_fade); infl_sub.scale = (max(vis, 0.0001),) * 3
    coins[hero]['hero'] = True
    bpy.app.handlers.frame_change_pre.append(handler)

# ================= SEGMENT B/C: six cohorts (684 coins) =================
def build_BC(seg):
    random.seed(23)
    cols, sp, gap = 10, 0.68, 1.6
    block_w = cols * sp
    total_w = 6 * block_w + 5 * gap
    coins = []  # dicts with block index, role
    blocks_x = []
    for b, (label, n, dead, zero, infl_v) in enumerate(COHORTS):
        bx = -total_w / 2 + b * (block_w + gap) + block_w / 2
        blocks_x.append(bx)
        order = list(range(n)); random.shuffle(order)
        roles = {}
        alive = n - dead
        for i in order[:alive]: roles[i] = 'alive'
        for i in order[alive:alive + (dead - zero)]: roles[i] = 'dead'
        for i in order[alive + (dead - zero):]: roles[i] = 'zero'
        for i in range(n):
            r, c = divmod(i, cols)
            x = bx + (c - (cols - 1) / 2) * sp
            y = (r - 5.5) * sp
            ob = make_coin(x, y, 0.05, radius=0.30)
            coins.append({'ob': ob, 'x': x, 'y': y, 'role': roles[i], 'block': b,
                          'jitter': random.random()})
    # UOF coin: an alive coin in block 5, front row
    uof = None
    for c in coins:
        if c['block'] == 5 and c['role'] == 'alive' and c['y'] < -3:
            uof = c; break
    uof['uof'] = True
    # light pillars per block
    pillars = []
    for b, (label, n, dead, zero, infl_v) in enumerate(COHORTS):
        h = 0.6 + math.log10(infl_v / 12922.2) * 3.4
        ob = make_box((blocks_x[b], 0, 0), (0.13, 0.13, 0.01), (1.0, 0.7, 0.25), 1.9)
        lab = make_text(f"{infl_v:,.1f}", (blocks_x[b], -6.4, 0.6), 0.62, (1.0, 0.8, 0.4), 2.2)
        dat = make_text(label, (blocks_x[b], -6.6, 0.35), 0.5, (0.7, 0.72, 0.8), 1.2)
        pillars.append({'ob': ob, 'h': h, 'lab': lab, 'dat': dat, 'x': blocks_x[b]})
    title = make_text("", (0, -9.5, 3.4), 1.5, (1, 1, 1), 1.9)
    sub = make_text("", (0, -9.5, 1.7), 0.62, (0.78, 0.8, 0.88), 1.3)
    line = make_box((0, 0, 0.3), (total_w / 2, 0.04, 0.04), (0.75, 0.85, 1.0), 1.9)
    if seg == 'B':
        CAM = [
            (0.0, (0, -34, 17), (0, 0, 0)),
            (5.7, (-9, -30, 14), (-4, 0, 0)),
            (10.6, (7, -30, 14), (3, 0, 0)),
            (14.0, (-14, -24, 11), (-16, 0, 1.5)),
            (20.3, (10, -26, 15), (8, 0, 3)),
            (23.5, (16, -22, 13), (blocks_x[5], 0, 2.5)),
            (30.0, (blocks_x[5] + 6, -22, 11.5), (blocks_x[5], 0, 4.2)),
            (36.0, (-20, -26, 12), (-10, 0, 0.5)),
            (41.7, (14, -30, 15), (6, 0, 1)),
            (48.6, (0, -38, 20), (0, 0, 1)),
        ]
    else:
        CAM = [
            (0.0, (0, -40, 20), (0, 0, 1.5)),
            (7.26, (0, -54, 31), (0, 0, 2.5)),
        ]
    # pillar rise times (segment-local): clicks at 11.3/14.3/17.3/20.3 for blocks 0/3/4/5
    rise_t = [11.3, 12.8, 15.8, 14.3, 17.3, 20.3]
    death_rates = [65.8, 76.2, 86.4, 82.1, 78.4, 76.2]
    rate_texts = [make_text(f"{death_rates[b]:.1f}%", (blocks_x[b], 5.4, 0.8), 0.66,
                            (0.88, 0.9, 1.0), 1.7) for b in range(6)]
    def handler(sc):
        t = (sc.frame_current - 1) / FPS
        cam_at(CAM, t)
        if seg == 'C':
            global_fade = 1.0 - ss(6.3, 7.26, t)
            tt = 99.0  # everything in final state
        else:
            global_fade = 1.0 - 0.35 * ss(48.0, 48.6, t)
            tt = t
        for c in coins:
            ob, role, b = c['ob'], c['role'], c['block']
            alive = role == 'alive'
            col = GOLD if alive else DARK
            strength = 2.2 if alive else 1.0
            scale = 1.0; z = 0.05
            if role == 'zero':
                z -= 0.28; scale = 0.72
            # block drop-in 0-5.7 (segment B)
            if seg == 'B':
                drop_t = 0.3 + b * 0.75 + c['jitter'] * 0.25
                xd = clamp01((tt - drop_t) / 0.85)
                if xd <= 0:
                    scale = 0.0001; z = 7.0
                else:
                    fall = (1 - xd) ** 2
                    bounce = 0.35 * math.sin(xd * math.pi * 2.2) * (1 - xd) if xd < 1 else 0
                    z += 7.0 * fall + bounce
                    # born gold, die on landing+0.4
                    xdie = ss(drop_t + 1.15, drop_t + 1.75, tt)
                    if not alive:
                        col = lerp3(GOLD, DARK, xdie); strength = lerp(2.4, 1.0, xdie)
            # UOF eruption 23.5-36 (B); stays up in C
            if c.get('uof'):
                xu = ss(24.2, 27.5, tt) if seg == 'B' else 1.0
                z += 8.6 * ease_out(xu)
                scale *= 1 + 1.5 * xu
                strength += 2.2 * xu
                ob.rotation_euler = (math.radians(65) * xu, 0, tt * 1.4 * xu)
            ob.location = (c['x'], c['y'], z)
            ob.scale = (max(scale, 0.0001), max(scale, 0.0001), 1.0)
            set_emit(ob, col, strength * global_fade)
        # pillars
        for b, p in enumerate(pillars):
            if seg == 'B':
                xp = ease_out((tt - rise_t[b]) / 1.6)
                pulse = 1 + 0.05 * math.sin(tt * 2.2 + b) * ss(41.7, 43.0, tt)
            else:
                xp = 1.0; pulse = 1.0
            h = max(p['h'] * xp * pulse, 0.01)
            p['ob'].scale = (0.13, 0.13, h / 2)
            p['ob'].location = (p['x'], 0, h / 2)
            set_emit(p['ob'], (1.0, 0.7, 0.25), 1.9 * clamp01(xp * 3) * global_fade)
            lab_vis = ss(rise_t[b] + 1.2, rise_t[b] + 1.9, tt) if seg == 'B' else 1.0
            set_emit(p['lab'], (1.0, 0.8, 0.4), 2.2 * lab_vis * global_fade)
            p['lab'].scale = (max(lab_vis, 0.0001),) * 3
            p['lab'].location = (p['x'] + 1.5, -6.4, 0.6 + h * 0.55)
            dat_vis = ss(0.3 + b * 0.75, 1.1 + b * 0.75, tt) if seg == 'B' else 1.0
            set_emit(p['dat'], (0.7, 0.72, 0.8), 1.2 * dat_vis * global_fade)
            p['dat'].scale = (max(dat_vis, 0.0001),) * 3
        # death-rate labels 5.7-10.6 (B only)
        for b, rt in enumerate(rate_texts):
            vis = ss(6.0 + b * 0.55, 6.7 + b * 0.55, tt) * (1 - ss(10.2, 10.8, tt)) if seg == 'B' else 0.0
            set_emit(rt, (0.88, 0.9, 1.0), 1.7 * vis * global_fade)
            rt.scale = (max(vis, 0.0001),) * 3
        # median line sweep 36-48.6 (B); present in C
        if seg == 'B':
            xl = ss(36.0, 37.2, tt)
            line.location = (lerp(-total_w / 2, 0, xl), 0, 0.3)
            line.scale = (max(total_w / 2 * xl, 0.001), 0.04, 0.04)
            set_emit(line, (0.75, 0.85, 1.0), 1.9 * xl * global_fade)
        else:
            line.scale = (total_w / 2, 0.04, 0.04)
            set_emit(line, (0.75, 0.85, 1.0), 1.9 * global_fade)
        # titles
        if seg == 'B':
            if tt < 10.6:
                title.data.body = f"{round(684 * ease_out((tt - 2.2) / 2.4))} pools · {round(535 * ease_out((tt - 2.2) / 2.4))} dead"
                vis = ss(2.2, 2.9, tt) * (1 - ss(9.9, 10.6, tt))
                sub.data.body = "six days of Solana launches"
                svis = vis
            elif tt < 23.5:
                title.data.body = "66–86% die within a day"
                vis = ss(6.4, 7.2, tt) * (1 - ss(10.2, 10.8, tt))
                sub.data.body = ""
                svis = 0.0
                if tt > 10.8:
                    title.data.body = "headline inflation keeps jumping"
                    vis = ss(10.9, 11.6, tt) * (1 - ss(15.5, 16.2, tt))
            elif tt < 36.0:
                title.data.body = "UOF +11,221,676.9%"
                vis = ss(25.0, 25.8, tt) * (1 - ss(31.5, 32.2, tt))
                sub.data.body = "95.1% of the top-ten average"
                svis = ss(27.5, 28.3, tt) * (1 - ss(31.5, 32.2, tt))
            else:
                title.data.body = "median: -100%, every day"
                vis = ss(37.0, 37.8, tt) * (1 - ss(44.5, 45.2, tt))
                sub.data.body = ""
                svis = 0.0
            tx = blocks_x[5] * (ss(23.5, 25.0, tt) * (1 - ss(35.0, 36.5, tt)))
            title.location = (tx, -7.5, 5.6); sub.location = (tx, -7.5, 3.9)
            set_emit(title, (1, 1, 1), 1.9 * vis * global_fade); title.scale = (max(vis, 0.0001),) * 3
            set_emit(sub, (0.78, 0.8, 0.88), 1.3 * svis * global_fade); sub.scale = (max(svis, 0.0001),) * 3
        else:
            title.data.body = "Honest Top"
            title.location = (0, -13, 8.2)
            vis = ss(3.4, 4.4, t)
            set_emit(title, (1, 1, 1), 2.0 * vis * global_fade); title.scale = (max(vis, 0.0001),) * 3
            sub.data.body = "the honest ranking, dead coins included"
            sub.location = (0, -13, 5.9)
            svis = ss(4.2, 5.0, t)
            set_emit(sub, (0.78, 0.8, 0.88), 1.3 * svis * global_fade); sub.scale = (max(svis, 0.0001),) * 3
    bpy.app.handlers.frame_change_pre.append(handler)

if SEG == 'A':
    build_A()
else:
    build_BC(SEG)

# ---- render settings (verified config) ----
scene.frame_start, scene.frame_end = F0, F1
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 1920; scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 92
os.makedirs(OUT, exist_ok=True)
scene.render.filepath = os.path.join(OUT, "frame_")
try: scene.eevee.taa_render_samples = 1
except Exception as e: print("taa fail", e)
try: scene.eevee.use_raytracing = False
except Exception as e: print("rt fail", e)
ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
rl = ng.nodes.new("CompositorNodeRLayers")
glare = ng.nodes.new("CompositorNodeGlare")
glare.inputs['Type'].default_value = 'Bloom'
glare.inputs['Threshold'].default_value = 0.6
out_node = ng.nodes.new("NodeGroupOutput")
ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
ng.links.new(glare.outputs["Image"], out_node.inputs["Image"])
scene.compositing_node_group = ng
print(f"SCENE READY seg={SEG} frames={F0}-{F1} out={OUT}", flush=True)
import time
t0 = time.time()
bpy.ops.render.render(animation=True)
print("RENDER DONE seconds=", round(time.time() - t0, 1), flush=True)
