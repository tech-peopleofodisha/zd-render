"""Trapped in an elevator for 41 hours (New York, October 1999). 39.5 s, 44 caption chunks.

Sets: a night street and tower (x 0), the lobby (x 300), the elevator shaft with four cars (x 600).
Facts (New Yorker story via The Week; ABC News): Friday night around 11, went down for a cigarette; lights blinked
and Express Car 30 stopped; intercom no answer; pulled the alarm button out; pried doors to a wall marked "13";
ceiling hatch locked; a security camera taped it, split screen showed men doing maintenance in three other
elevators; smoked all his cigarettes, lay still for hours; Sunday 4 pm a voice asked "Is there someone in there?";
41 hours; never learned why it stopped.

python3 videos/elevator41/video.py --chunks [--res 360]      one preview still per chunk
python3 videos/elevator41/video.py --still 9.5 20.1
python3 videos/elevator41/video.py --anim [--f0 --f1 --every --offset] [--res 1080 --samples 8]
python3 videos/elevator41/video.py --previz                   fast whole-video camera check (no people detail)
python3 videos/elevator41/video.py --feeds                    render the four security-camera feed images
"""
import sys, os, math, json, time, argparse, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import bpy
from mathutils import Vector
from zd3 import *
import cmu, ph, director

ap = argparse.ArgumentParser()
ap.add_argument("--still", nargs="*", type=float); ap.add_argument("--chunks", action="store_true"); ap.add_argument("--anim", action="store_true")
ap.add_argument("--previz", action="store_true"); ap.add_argument("--feeds", action="store_true")
ap.add_argument("--pct", type=int, default=100); ap.add_argument("--samples", type=int, default=8)
ap.add_argument("--res", type=int, default=720); ap.add_argument("--f0", type=int, default=1); ap.add_argument("--f1", type=int, default=0)
ap.add_argument("--only", nargs="*", type=int); ap.add_argument("--look", nargs=8, type=float)
ap.add_argument("--every", type=int, default=1); ap.add_argument("--offset", type=int, default=0)
a = ap.parse_args()

OUT = os.environ.get("ZD_OUT", HERE)
os.makedirs(OUT, exist_ok=True)
T = json.load(open(f"{HERE}/timing.json"))
FPS = 30; DUR = T["dur"]; NF = int(round(DUR * FPS))
c = [ch["t0"] for ch in T["chunks"]] + [DUR]
fr = lambda t: int(round(t * FPS)) + 1
FONT = os.path.join(HERE, "..", "..", "fonts", "OpenSans.ttf")

sc = reset(fps=FPS, res=(a.res, a.res * 16 // 9), samples=a.samples)
sc.render.resolution_percentage = a.pct
sc.frame_start, sc.frame_end = 1, NF
sc.view_settings.exposure = -0.95
sc.view_settings.look = "AgX - Punchy"
sc.render.motion_blur_shutter = 0.25
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
random.seed(41)


def show(objs, spans):
    """Render objs only inside the (t0, t1) spans."""
    for ob in objs:
        ob.hide_render = True; ob.keyframe_insert("hide_render", frame=0)
        for t0, t1 in spans:
            ob.hide_render = False; ob.keyframe_insert("hide_render", frame=fr(t0))
            ob.hide_render = True; ob.keyframe_insert("hide_render", frame=fr(t1))


def hide(objs, spans):
    """Render objs except inside the (t0, t1) spans."""
    for ob in objs:
        ob.hide_render = False; ob.keyframe_insert("hide_render", frame=0)
        for t0, t1 in spans:
            ob.hide_render = True; ob.keyframe_insert("hide_render", frame=fr(t0))
            ob.hide_render = False; ob.keyframe_insert("hide_render", frame=fr(t1))


def keys(ob, path, pairs, idx=-1):
    for t_, v in pairs:
        if idx >= 0:
            getattr(ob, path)[idx] = v
        else:
            setattr(ob, path, v)
        ob.keyframe_insert(path, frame=fr(t_), index=idx)


def text3d(name, s, loc, size, m, rot=(math.pi / 2, 0, 0), extrude=0.0, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = s; cu.size = size; cu.extrude = extrude
    cu.align_x = align; cu.align_y = "CENTER"
    try:
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    except Exception:
        pass
    ob = bpy.data.objects.new(name, cu); sc.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = rot; assign(ob, m)
    return ob


def light(name, kind, loc, energy, color="#ffffff", size=1.0, rot=(0, 0, 0)):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = hexrgb(color)[:3]
    if kind == "AREA":
        ld.size = size
    elif kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = size
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.location = loc; ob.rotation_euler = rot
    return ob


def facade_mat(name, w, h, seed, lit=0.4, wall="#1c2028", glow=2.2, warm="#ffcf8a"):
    """Tower wall with a grid of windows, some lit. Object-space coords of a 1x1 plane, scaled to w x h metres."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (w / 1.7, h / 3.9, 1); mp.inputs["Location"].default_value = (seed * 0.37, 0, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    br = nt.nodes.new("ShaderNodeTexBrick"); br.offset = 0.0; br.squash = 1.0
    br.inputs["Color1"].default_value = hexrgb(warm); br.inputs["Color2"].default_value = (0.012, 0.016, 0.024, 1)
    br.inputs["Mortar"].default_value = hexrgb(wall); br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.16; br.inputs["Bias"].default_value = 1 - 2 * lit
    br.inputs["Brick Width"].default_value = 1.0; br.inputs["Row Height"].default_value = 1.0
    nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], bsdf.inputs["Base Color"])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(br.outputs["Fac"], inv.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = glow
    nt.links.new(inv.outputs[0], mul.inputs[0])
    nt.links.new(br.outputs["Color"], bsdf.inputs["Emission Color"]); nt.links.new(mul.outputs[0], bsdf.inputs["Emission Strength"])
    bsdf.inputs["Roughness"].default_value = 0.35
    return m


def tower(name, cx, cy, w, d, h, seed, lit=0.35, wall="#2a2f38"):
    """Four window walls and a roof."""
    for k, (dx, dy, rz, ww) in enumerate(((0, -d / 2, 0, w), (0, d / 2, math.pi, w), (w / 2, 0, math.pi / 2, d), (-w / 2, 0, -math.pi / 2, d))):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(cx + dx, cy + dy, h / 2))
        p_ = bpy.context.object; p_.name = f"{name}_{k}"; p_.scale = (ww, h, 1); p_.rotation_euler = (math.pi / 2, 0, rz)
        assign(p_, facade_mat(f"{name}_m{k}", ww, h, seed + k, lit, wall))
    box(f"{name}_roof", (w, d, 0.6), (cx, cy, h), material(f"{name}_roofm", "#1c2026", 0.8))


# =====================================================================================
# SET A: night street and the tower (x 0). Facade at y = 6, street toward -y.
# =====================================================================================
asphalt = ph.texture("asphalt_02", scale=0.25, fallback="#22252a", rough=0.8, name="asphalt")
plane("street", (240, 120), (0, -40, 0), asphalt)
side = ph.texture("concrete_pavers", scale=0.5, fallback="#6f6c66", rough=0.85, name="sidewalk")
box("sidewalk", (120, 7.0, 0.16), (0, 2.5, 0.08), side)
box("curb", (120, 0.25, 0.18), (0, -1.1, 0.09), material("curbm", "#8a8780", 0.8))
tower("our", 0, 21, 32, 30, 220, 3, lit=0.38, wall="#262a31")
# lobby glass at street level, lit warm from inside
box("lobby_glass", (24, 0.1, 5.5), (0, 5.95, 2.9), material("lglass", "#141820", 0.08, 0.3, emit="#ffd9a0", emit_strength=0.22))
for x_ in range(-12, 13, 3):
    box("mullion", (0.18, 0.18, 5.6), (x_, 5.85, 2.95), material("mullm", "#111317", 0.4, 0.8))
box("canopy", (8, 2.4, 0.3), (0, 4.8, 5.4), material("canopym", "#14171c", 0.5, 0.6))
box("door_frame", (2.6, 0.2, 3.0), (0, 5.8, 1.55), material("doorfm", "#1b1d22", 0.35, 0.9))
box("door_glow", (2.2, 0.1, 2.7), (0, 5.75, 1.45), material("doorgm", "#3a3226", 0.2, emit="#ffe2b0", emit_strength=0.6))
light("canopy_light", "AREA", (0, 4.2, 5.1), 380, "#ffd9a8", size=5, rot=(0, 0, 0))
nbr = [(-34, 28, 22, 24, 160), (36, 26, 24, 22, 120), (-60, 50, 26, 26, 240), (62, 46, 22, 30, 190), (-24, 70, 30, 24, 300),
       (28, 76, 26, 26, 260), (-90, 40, 30, 30, 140), (92, 34, 26, 26, 210), (0, 110, 40, 30, 330), (-48, -60, 30, 24, 90),
       (50, -64, 28, 26, 110)]
for i, (x_, y_, w_, d_, h_) in enumerate(nbr):
    tower(f"nb{i}", x_, y_, w_, d_, h_, 10 + i * 7, lit=random.uniform(0.22, 0.42), wall=random.choice(["#1c2028", "#2a2520", "#20242a"]))
for x_ in (-10, 10):
    cyl("lamp_post", 0.09, 6.5, (x_, -0.6, 3.25), material("lampp", "#1a1c20", 0.5, 0.7))
    cyl("lamp_head", 0.35, 0.25, (x_, -0.2, 6.5), material("lamph", "#fff4dc", 0.3, emit="#ffe0a8", emit_strength=10))
    light("street_l", "POINT", (x_, -0.2, 6.2), 700, "#ffcf90", size=0.4)
# NYC-style sidewalk clock, reading about 11:00
CLK = Vector((5.2, 1.2, 0))
cyl("sclk_post", 0.12, 3.4, CLK + Vector((0, 0, 1.7)), material("sclkp", "#1d3b2c", 0.4, 0.6))


def clock_face(name, loc, radius, rot_x, h_angle, m_angle, rim="#c9a64a", face="#f4efe2", glow=0.6, spin=None, depth=0.08):
    """A round clock: face disc, rim, hour and minute hands. spin: [(t, hour_deg, minute_deg), ...]."""
    grp = empty(name, loc); grp.rotation_euler = (rot_x, 0, 0)
    d_ = cyl(f"{name}_rim", radius * 1.08, depth, (0, 0, 0), material(f"{name}_rimm", rim, 0.3, 0.9), rot=(0, 0, 0)); d_.parent = grp
    f_ = cyl(f"{name}_face", radius, depth * 1.1, (0, 0, 0), material(f"{name}_facem", face, 0.5, emit=face, emit_strength=glow)); f_.parent = grp
    hm = material(f"{name}_hand", "#14161a", 0.4)
    for k in range(12):
        tk = box(f"{name}_tick", (radius * 0.05, radius * 0.16, 0.01), (math.sin(k * math.pi / 6) * radius * 0.82, math.cos(k * math.pi / 6) * radius * 0.82, depth * 0.6), hm,
                 rot=(0, 0, -k * math.pi / 6)); tk.parent = grp
    hands = []
    for hn, L, wd, ang in (("h", 0.5, 0.07, h_angle), ("m", 0.78, 0.045, m_angle)):
        piv = empty(f"{name}_{hn}piv", (0, 0, depth * 0.7)); piv.parent = grp
        hb = box(f"{name}_{hn}", (radius * wd, radius * L, 0.012), (0, radius * L / 2 - radius * 0.06, 0), hm); hb.parent = piv
        piv.rotation_euler = (0, 0, -math.radians(ang)); hands.append(piv)
    if spin:
        for t_, hd, md in spin:
            for piv, ang in zip(hands, (hd, md)):
                piv.rotation_euler = (0, 0, -math.radians(ang)); piv.keyframe_insert("rotation_euler", frame=fr(t_), index=2)
    return grp


clock_face("sclk_s", CLK + Vector((0, -0.07, 3.75)), 0.42, math.pi / 2, 330, 0, glow=1.4)     # street side
clock_face("sclk_n", CLK + Vector((0, 0.07, 3.75)), 0.42, -math.pi / 2, 330, 0, glow=1.4)
box("sclk_body", (0.98, 0.12, 0.98), CLK + Vector((0, 0, 3.75)), material("sclkb", "#1d3b2c", 0.4, 0.6))
# moonlight + a dark blue sky (an HDRI replaces the sky on the render runners)
moon = light("moon", "SUN", (0, 0, 50), 0.9, "#9fb4ff", rot=(math.radians(55), 0, math.radians(-30)))
light("ext_blue_fill", "AREA", (0, -30, 25), 9000, "#6f8cff", size=40, rot=(math.radians(60), 0, 0))
w = sc.world; w.node_tree.nodes["Background"].inputs[0].default_value = hexrgb("#0e1830"); w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
ph.hdri("rooftop_night", strength=0.5, rot_z=40)

# the man outside: walks out of the door and lights up
nw_ext = person("Business_Male_06", loc=(0.3, 5.5, 0.16), rot_z=0)
animate(nw_ext, "m_walk_neutral_01", start=1, folder="all_animations_max_motextr_xy")
cmu.animate_cmu(nw_ext, "80_28", start=fr(1.75), frames=fr(9.0) - fr(1.75), trim=1.0, origin="auto", root_motion=False, blend=10)
blinks(nw_ext, [fr(t_) for t_ in (0.8, 2.6, 5.9, 7.4)])
cig_m = material("cig", "#f2f0ea", 0.6); tip_m = material("cigtip", "#ff7a2a", 0.4, emit="#ff6a20", emit_strength=8)


def cigarette(p, name):
    """A cigarette held in the right hand."""
    root = empty(name, (0, 0, 0))
    cn = root.constraints.new("CHILD_OF"); cn.target = p["arm"]; cn.subtarget = "Bip01 R Finger2"
    cn.inverse_matrix = __import__("mathutils").Matrix.Identity(4)
    c_ = cyl(f"{name}_paper", 0.0045, 0.085, (0, 0, 0), cig_m, verts=10, rot=(0, math.pi / 2, 0)); c_.parent = root
    t_ = cyl(f"{name}_tip", 0.0047, 0.006, (0.043, 0, 0), tip_m, verts=10, rot=(0, math.pi / 2, 0)); t_.parent = root
    root.scale = (100, 100, 100)    # armature space is centimetres
    return root


cig_ext = cigarette(nw_ext, "cig_ext"); show([cig_ext] + list(cig_ext.children), [(1.9, 10.0)])

# =====================================================================================
# SET B: the lobby (x 300). Elevator bank on the north wall (y = 6), glass facade south (y = -6).
# =====================================================================================
L0 = Vector((300, 0, 0))
marble = ph.texture("floor_tiles_04", scale=0.5, fallback="#d9d2c6", rough=0.25, name="marble")
box("lb_floor", (18, 13, 0.2), L0 + Vector((0, 0, -0.1)), marble)
stone = material("lb_stone", "#b9a98f", 0.6)
DOORX = [-4.5, -1.5, 1.5, 4.5]; CAR30 = 2
edges = [-9.0] + [x for dx in DOORX for x in (dx - 0.65, dx + 0.65)] + [9.0]
for k in range(0, len(edges), 2):
    x0_, x1_ = edges[k], edges[k + 1]
    box("lb_wall_n", (x1_ - x0_, 0.3, 2.45), L0 + Vector(((x0_ + x1_) / 2, 6.4, 1.225)), stone)
box("lb_wall_n_top", (18, 0.3, 3.05), L0 + Vector((0, 6.4, 2.45 + 1.525)), stone)
dark_stone = material("lb_dark", "#3d332b", 0.35)
box("lb_base_n", (18, 0.04, 0.18), L0 + Vector((0, 6.23, 0.09)), dark_stone)
box("lb_band_n", (18, 0.04, 0.12), L0 + Vector((0, 6.23, 3.1)), dark_stone)
for x_ in (-9, 9):
    box("lb_base_side", (0.04, 13, 0.18), L0 + Vector((x_ * 0.985, 0, 0.09)), dark_stone)
box("lb_directory", (0.05, 1.6, 1.1), L0 + Vector((8.83, 2.0, 1.7)), material("lb_dir", "#141414", 0.3))
for r in range(9):
    box("lb_dir_line", (0.01, 1.2, 0.03), L0 + Vector((8.8, 2.0, 2.1 - r * 0.1)), material("lb_dirt", "#e8e2d0", 0.4, emit="#ffffff", emit_strength=0.4))
box("lb_wall_w", (0.3, 13, 5.5), L0 + Vector((-9, 0, 2.75)), stone)
box("lb_wall_e", (0.3, 13, 5.5), L0 + Vector((9, 0, 2.75)), stone)
box("lb_ceiling", (18, 13, 0.3), L0 + Vector((0, 0, 5.6)), material("lb_ceil", "#e8e2d6", 0.8))
panels = []
for x_ in (-6, -2, 2, 6):
    for y_ in (-3, 1.5):
        panels.append(box("lb_panel", (2.2, 1.0, 0.04), L0 + Vector((x_, y_, 5.43)), material("lb_panelm", "#fff6e6", 0.4, emit="#fff1d8", emit_strength=3.0)))
lb_fill = light("lb_fill", "AREA", L0 + Vector((0, 0, 5.2)), 2400, "#ffe9cc", size=12)
# glass facade with the city behind it (night) or a bright sky (Sunday afternoon)
box("lb_glass", (18, 0.06, 5.4), L0 + Vector((0, -6.4, 2.7)), material("lb_glassm", "#c8d8e8", 0.05, alpha=0.15))
for x_ in range(-9, 10, 3):
    box("lb_mull", (0.15, 0.25, 5.5), L0 + Vector((x_, -6.4, 2.75)), material("lb_mullm", "#22252b", 0.4, 0.8))
bp = plane("lb_backdrop_night", (90, 40), L0 + Vector((0, -40, 15)), facade_mat("lb_bdn", 90, 40, 77, 0.35, "#0b1020", glow=2.0), rot=(math.pi / 2, 0, 0))
bd = plane("lb_backdrop_day", (90, 40), L0 + Vector((0, -39.5, 15)), material("lb_bdd", "#bcd6ee", 0.9, emit="#d8e8f8", emit_strength=2.5), rot=(math.pi / 2, 0, 0))
DAY = [(c[3], c[5]), (c[38], DUR + 1)]
show([bd], DAY)
sun_day = light("lb_sun", "SUN", L0 + Vector((0, 0, 30)), 0.0, "#fff1dc", rot=(math.radians(55), 0, math.radians(15)))
for t0_, t1_ in DAY:
    keys(sun_day.data, "energy", [(t0_ - 0.04, 0.0), (t0_, 3.5), (t1_ - 0.04, 3.5), (t1_, 0.0)])
# the elevator bank: four doors, car 30 is the third
steel = material("steel", "#c9ccd0", 0.28, 1.0)
bronze = material("bronze", "#6d5434", 0.35, 0.9)
lb_doors = []
for i, dx in enumerate(DOORX):
    for sx in (-0.7, 0.7):
        box("lb_jamb", (0.1, 0.24, 2.55), L0 + Vector((dx + sx, 6.2, 1.275)), bronze, bevel=0.01)
    box("lb_head", (1.5, 0.24, 0.12), L0 + Vector((dx, 6.2, 2.5)), bronze, bevel=0.01)
    lft = box("lb_door_l", (0.56, 0.06, 2.3), L0 + Vector((dx - 0.28, 6.08, 1.15)), steel)
    rgt = box("lb_door_r", (0.56, 0.06, 2.3), L0 + Vector((dx + 0.28, 6.08, 1.15)), steel)
    lb_doors.append((lft, rgt))
    box("lb_ind", (0.5, 0.05, 0.22), L0 + Vector((dx, 6.08, 2.85)), material("lb_indm", "#1a1410", 0.4))
    if i == CAR30:          # Express Car No. 30 is from the story; the other cars get no number
        text3d("lb_ind_txt", "30", L0 + Vector((dx, 6.04, 2.85)), 0.15, material("lb_indt", "#ffb347", 0.4, emit="#ffa030", emit_strength=6))
    cyl("lb_call", 0.035, 0.03, L0 + Vector((dx + 0.95, 6.1, 1.1)), material("lb_callm", "#fff0c8", 0.3, emit="#ffe0a0", emit_strength=4), rot=(math.pi / 2, 0, 0))
# car 30's lobby doors open at the end (and in the flash-forward)
dl, dr = lb_doors[CAR30]
for ob, s_ in ((dl, -1), (dr, 1)):
    x0 = ob.location.x
    keys(ob, "location", [(0, x0), (c[3] - 0.25, x0), (c[3] + 0.15, x0 + s_ * 0.5), (c[5], x0 + s_ * 0.5), (c[5] + 0.01, x0),
                          (c[42] - 0.2, x0), (c[42] + 0.2, x0 + s_ * 0.5)], idx=0)
# the empty car behind the open doors (lit, flickering at the very end)
box("lb_car_back", (1.6, 0.05, 2.4), L0 + Vector((DOORX[CAR30], 7.9, 1.2)), steel)
box("lb_car_l", (0.05, 1.6, 2.4), L0 + Vector((DOORX[CAR30] - 0.8, 7.1, 1.2)), steel)
box("lb_car_r", (0.05, 1.6, 2.4), L0 + Vector((DOORX[CAR30] + 0.8, 7.1, 1.2)), steel)
box("lb_car_floor", (1.6, 1.6, 0.05), L0 + Vector((DOORX[CAR30], 7.1, 0.0)), material("carfl", "#2c2b29", 0.6))
lb_car_light = box("lb_car_ceil", (1.6, 1.6, 0.05), L0 + Vector((DOORX[CAR30], 7.1, 2.4)), material("lb_carl", "#fff6e2", 0.4, emit="#fff0d0", emit_strength=5))
# the clock over the elevators: 11 o'clock at night; spins through 41 hours in the flash-forward; 4:00 on Sunday
CLOCK = L0 + Vector((0, 6.22, 3.75))
clock_face("lb_clock", CLOCK + Vector((0, -0.07, 0)), 0.55, math.pi / 2, 330, 0, rim="#b8954a", glow=0.8,
           spin=[(0, 330, 0), (c[4] + 0.1, 330, 0), (c[5] - 0.08, 330 + 41 * 30, 41 * 360), (c[5], 330, 0), (c[38] - 0.05, 330, 0), (c[38], 120, 0), (DUR, 121, 12)])
# the security desk with four monitors (each shows one car)
ph.model("metal_office_desk", loc=L0 + Vector((-5.5, -1.5, 0)), rot_z=math.pi, fallback=(2.0, 0.95, 0.79), fallback_color="#4a4f57")
ph.model("plastic_monobloc_chair_01", loc=L0 + Vector((-5.5, -2.4, 0)), rot_z=0, fallback=(0.64, 0.63, 0.88))
ph.model("Sofa_01", loc=L0 + Vector((4.5, -3.5, 0)), rot_z=0, fallback=(1.57, 0.66, 0.8), fallback_color="#6b4a3a")
ph.model("modern_arm_chair_01", loc=L0 + Vector((7.0, -1.5, 0)), rot_z=math.radians(-110), fallback=(0.82, 0.99, 1.0), fallback_color="#6b4a3a")
ph.model("modern_coffee_table_01", loc=L0 + Vector((4.8, -1.8, 0)), fallback=(1.2, 0.6, 0.39), fallback_color="#3b2a20")
for x_, y_ in ((-8.0, 5.4), (8.0, 5.4), (-8.0, -5.4), (8.0, -5.4)):
    ph.model("potted_plant_01", loc=L0 + Vector((x_, y_, 0)), fallback=(0.6, 0.6, 1.4), fallback_color="#2f6a3a")
MON = []
crt = material("crt", "#d7d2c4", 0.5)
FEEDS = [f"{HERE}/feed_{k}.png" for k in range(4)]
for k in range(4):
    pos = L0 + Vector((-6.2 + (k % 2) * 0.68 + (k // 2) * 0.0, -1.25, 0.79 + 0.27 + (k // 2) * 0.55))
    box("crt_body", (0.62, 0.5, 0.52), pos + Vector((0, 0.2, 0)), crt, bevel=0.03)
    scr_m = image_mat(f"feed{k}", FEEDS[k], 0.3, emit=1.6) if os.path.exists(FEEDS[k]) else material(f"feed{k}", "#8fa6a0", 0.3, emit="#7f968f", emit_strength=1.2)
    plane("crt_screen", (0.5, 0.38), pos + Vector((0, -0.056, 0)), scr_m, rot=(math.pi / 2, 0, 0))
    MON.append(pos + Vector((0, -0.056, 0)))
# lobby people: two guards and a maintenance man (Sunday), and the man himself coming out
gd1 = person("Security_Male_01", loc=L0 + Vector((-0.6, 4.4, 0)), rot_z=math.radians(-150))
animate(gd1, "m_idle_look_around_02", start=1)
show(gd1["meshes"], DAY)
blinks(gd1, [fr(t_) for t_ in (3.6, 33.4, 35.0, 37.4, 38.6)])
mt = person("Construction_Male_04", loc=L0 + Vector((3.3, 5.4, 0)), rot_z=math.radians(-25))
animate(mt, "m_cell_phone_talk_01", start=1)
show(mt["meshes"], DAY)
box("lb_service_panel", (0.5, 0.08, 0.7), L0 + Vector((3.95, 6.2, 1.45)), material("svc", "#8c7a5c", 0.35, 0.8))
box("lb_service_red", (0.12, 0.04, 0.12), L0 + Vector((3.95, 6.14, 1.6)), material("svcr", "#c0261c", 0.4, emit="#ff3020", emit_strength=2))
blinks(mt, [fr(t_) for t_ in (33.3, 34.3, 35.1, 37.6, 38.9)])
nw_lb = person("Business_Male_06", loc=L0 + Vector((DOORX[CAR30], 7.4, 0)), rot_z=0)
animate(nw_lb, "m_idle_nervous_01", start=1)
animate(nw_lb, "m_walk_bruised", start=fr(c[3]) - 3, folder="all_animations_max_motextr_xy", blend=6)
animate(nw_lb, "m_idle_breathe_01", start=fr(c[5]) + 2, blend=2)
animate(nw_lb, "m_walk_bruised", start=fr(c[42]) - 2, folder="all_animations_max_motextr_xy", blend=6)
face_keys(nw_lb, "AK_03_BrowInnerUp", [(1, 0.7)]); face_keys(nw_lb, "AK_09_EyeBlinkLeft", [(1, 0.3)]); face_keys(nw_lb, "AK_10_EyeBlinkRight", [(1, 0.3)])
show(nw_lb["meshes"], [(c[3] - 0.3, c[5]), (c[42] - 0.3, DUR + 1)])

# =====================================================================================
# SET C: the shaft (x 600). Four cars side by side, car 30 on the right. Car floor at z = 50.
# =====================================================================================
S0 = Vector((600, 0, 0)); ZS = 50.0; CARX = [S0.x + k * 2.4 for k in range(4)]
concrete = ph.texture("concrete_floor_02", scale=0.4, fallback="#7c7a75", rough=0.9, name="shaftwall")
box("sh_back", (10.4, 0.3, 30), Vector((S0.x + 3.6, 1.35, ZS + 1)), concrete)
for k in range(5):
    box("sh_div", (0.2, 2.6, 30), Vector((S0.x - 1.2 + k * 2.4, 0.0, ZS + 1)), concrete)
for z_ in (ZS - 6.2, ZS - 2.2, ZS + 1.8 + 2.0, ZS + 7.8):
    box("sh_slab", (10.4, 0.6, 0.35), Vector((S0.x + 3.6, -1.15, z_)), concrete)
# the shaft wall facing car 30's doors, marked 13 three times (visible only from inside the car)
wall13 = box("sh_wall13", (2.2, 0.15, 4.0), Vector((CARX[3], -1.25, ZS + 1.2)), concrete)
paint13 = material("paint13", "#e8e2d2", 0.7)
w13 = [text3d(f"t13_{k}", "13", Vector((CARX[3] - 0.55 + k * 0.55, -1.165, ZS + 1.25 + (k % 2) * 0.35)), 0.32, paint13) for k in range(3)]
for ob in w13:
    ob.rotation_euler = (math.pi / 2, 0, math.pi)
CUT = [(c[9], c[11]), (c[29] + 1.0, c[34]), (c[19], c[21])]   # dollhouse views: car fronts and the 13 wall hidden
hide([wall13] + w13, [(c[9], c[11]), (c[29] + 1.0, c[34])])
# car light spilling through the pried gap onto the 13 wall
spill = light("gap_spill", "SPOT", Vector((CARX[3], -0.8, ZS + 1.55)), 0, "#fff1dc", size=0.05, rot=(math.radians(90), 0, math.pi))
spill.data.spot_size = math.radians(70)
keys(spill.data, "energy", [(c[22], 0), (c[23], 0), (c[23] + 0.3, 60), (c[25], 60), (c[25] + 0.04, 0)])
sh_dark = light("sh_amb", "AREA", Vector((S0.x + 3.6, -6, ZS + 3)), 1200, "#9fb2d8", size=10, rot=(math.radians(90), 0, 0))
cars = []
for k, x_ in enumerate(CARX):
    root = empty(f"car{k}", Vector((x_, 0, ZS)))
    parts = []
    m_w = steel if k == 3 else material(f"car{k}w", "#b8bcc2", 0.32, 1.0)
    parts.append(box(f"car{k}_back", (1.7, 0.06, 2.45), Vector((0, 0.73, 1.22)), m_w))
    parts.append(box(f"car{k}_l", (0.06, 1.5, 2.45), Vector((-0.83, 0, 1.22)), m_w))
    parts.append(box(f"car{k}_r", (0.06, 1.5, 2.45), Vector((0.83, 0, 1.22)), m_w))
    parts.append(box(f"car{k}_floor", (1.7, 1.5, 0.08), Vector((0, 0, -0.04)), material(f"car{k}f", "#33312e", 0.55)))
    parts.append(box(f"car{k}_roof", (1.72, 1.52, 0.12), Vector((0, 0, 2.5)), material(f"car{k}rf", "#55585c", 0.5, 0.6)))
    lt = box(f"car{k}_light", (1.3, 1.1, 0.03), Vector((0, 0, 2.43)), material(f"car{k}lt", "#fff6e4", 0.4, emit="#fff0d4", emit_strength=4.5))
    parts.append(lt)
    al = light(f"car{k}_al", "AREA", Vector((0, 0, 2.38)), 140, "#ffeed8", size=1.2, rot=(0, 0, 0)); al.parent = root
    rail = box(f"car{k}_rail", (1.4, 0.04, 0.04), Vector((0, 0.66, 0.95)), material("rail", "#9c8a6a", 0.25, 1.0)); parts.append(rail)
    front = [box(f"car{k}_fl", (0.3, 0.06, 2.45), Vector((-0.7, -0.73, 1.22)), m_w),
             box(f"car{k}_fr", (0.3, 0.06, 2.45), Vector((0.7, -0.73, 1.22)), m_w),
             box(f"car{k}_dl", (0.56, 0.05, 2.25), Vector((-0.27, -0.75, 1.12)), steel),
             box(f"car{k}_dr", (0.56, 0.05, 2.25), Vector((0.27, -0.75, 1.12)), steel),
             box(f"car{k}_ft", (1.7, 0.06, 0.2), Vector((0, -0.73, 2.35)), m_w)]
    for ob in parts + front:
        ob.parent = root
    cars.append(dict(root=root, front=front, light=lt, area=al))
    hide(front, [CUT[0], CUT[1]] if k == 3 else [(0, DUR + 1)])
car = cars[3]; CR = car["root"]
C30 = Vector((CARX[3], 0, ZS))
# car 30 rides up (cutaway), then stops with a jolt
keys(CR, "location", [(0, ZS - 5.0), (c[9], ZS - 5.0), (c[11], ZS), (c[13], ZS), (c[13] + 0.06, ZS + 0.05), (c[13] + 0.16, ZS - 0.02), (c[13] + 0.3, ZS)], idx=2)
# he pries car 30's doors apart a hand's width
for ob, s_ in ((cars[3]["front"][2], -1), (cars[3]["front"][3], 1)):
    x0 = ob.location.x
    keys(ob, "location", [(0, x0), (c[23], x0), (c[23] + 0.6, x0 + s_ * 0.13)], idx=0)
# panel inside car 30 (right front wall): buttons, intercom grille, red alarm button
pan = box("panel", (0.04, 0.32, 0.9), Vector((0.80, -0.45, 1.25)), material("panelm", "#d9dcdf", 0.4, 1.0)); pan.parent = CR
btn_m = material("btn", "#efe9dc", 0.3); btn_lit = material("btnlit", "#ffd27a", 0.3, emit="#ffb840", emit_strength=8)
ring_m = material("btnring", "#b8bcc0", 0.3, 1.0)
for r in range(5):
    for q in range(2):
        loc_ = Vector((0.7775, -0.52 + q * 0.11, 1.55 - r * 0.075))
        for nm_, rad_, dep_, x_, mm_ in (("btnring", 0.021, 0.003, 0.0, ring_m), ("btn", 0.016, 0.004, -0.001, btn_lit if (r, q) == (0, 1) else btn_m)):
            b = cyl(nm_, rad_, dep_, loc_ + Vector((x_, 0, 0)), mm_, rot=(0, math.pi / 2, 0)); b.parent = CR
            for pg in b.data.polygons:
                pg.use_smooth = False
grille = []
for r in range(4):
    for q in range(4):
        g_ = cyl("grille", 0.0055, 0.002, Vector((0.7755, -0.5 + q * 0.03, 1.18 - r * 0.03)), material("grillem", "#0b0b0b", 0.6), verts=12, rot=(0, math.pi / 2, 0)); g_.parent = CR; grille.append(g_)
        for pg in g_.data.polygons:
            pg.use_smooth = False
glow_m = material("intglow", "#8f9398", 0.35, 0.9, emit="#ffb040", emit_strength=0.0)
igl = cyl("intercom_glow", 0.07, 0.006, Vector((0.779, -0.455, 1.135)), glow_m, rot=(0, math.pi / 2, 0)); igl.parent = CR
for pg in igl.data.polygons:
    pg.use_smooth = False
em = glow_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
for t_, v in ((0, 0), (c[39] - 0.05, 0), (c[39], 6), (c[41] + 0.5, 6), (c[41] + 0.8, 0)):
    em.default_value = v; em.keyframe_insert("default_value", frame=fr(t_))
alarm = cyl("alarm_btn", 0.03, 0.03, Vector((0.765, -0.455, 1.0)), material("alarmm", "#d0201a", 0.3, emit="#ff2010", emit_strength=1.5), rot=(0, math.pi / 2, 0)); alarm.parent = CR
keys(alarm, "location", [(0, 0.765), (c[18] + 0.25, 0.765), (c[18] + 0.45, 0.735)], idx=0)
# ceiling hatch, corner dome camera, the alarm bell on the roof
hatch = box("hatch", (0.6, 0.6, 0.02), Vector((0, 0.1, 2.415)), material("hatchm", "#a7abb0", 0.3, 0.9)); hatch.parent = CR
for sx in (-0.27, 0.27):
    for sy in (-0.17, 0.37):
        s_ = cyl("screw", 0.012, 0.01, Vector((sx, sy, 2.405)), material("screwm", "#333333", 0.4, 0.8), verts=8); s_.parent = CR
dome_b = cyl("dome_base", 0.08, 0.03, Vector((-0.7, 0.62, 2.41)), material("domeb", "#e6e6e6", 0.4)); dome_b.parent = CR
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.065, location=(0, 0, 0)); dome = bpy.context.object; dome.name = "dome"
dome.location = Vector((-0.7, 0.62, 2.38)); dome.scale = (1, 1, 0.8); assign(dome, material("domem", "#0d0f12", 0.05, 0.3)); dome.parent = CR
bell_m = material("bellm", "#c62a1e", 0.35, 0.5)
roof_l = light("roof_light", "POINT", Vector((0.2, -0.3, 3.4)), 80, "#ffe2b8", size=0.3); roof_l.parent = CR
bell = cyl("bell", 0.16, 0.06, Vector((0.45, 0.2, 2.62)), bell_m, r2=0.13); bell.parent = CR
bell_piv = empty("bell_piv", Vector((0.45, 0.2, 2.62))); bell_piv.parent = CR; bell.parent = bell_piv; bell.location = (0, 0, 0)
for i in range(int((c[21] - c[19]) * FPS)):
    t_ = c[19] + i / FPS
    bell_piv.rotation_euler = (math.radians(4 * (1 if i % 2 else -1)), 0, 0); bell_piv.keyframe_insert("rotation_euler", frame=fr(t_), index=0)
# light flicker when it blinks, and a dimmer "hours" passing later
for k in (car["light"],):
    nd = k.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    pat = [(0, 4.5), (c[11] + 0.15, 4.5), (c[11] + 0.18, 0.2), (c[11] + 0.30, 0.2), (c[11] + 0.33, 4.5), (c[11] + 0.5, 4.5), (c[11] + 0.53, 0.3), (c[11] + 0.58, 4.5),
           (c[37], 4.5), (c[37] + 0.25, 2.0), (c[37] + 0.5, 4.5)]
    for t_, v in pat:
        nd.default_value = v; nd.keyframe_insert("default_value", frame=fr(t_))
    for t_, v in pat:
        car["area"].data.energy = v / 4.5 * 140; car["area"].data.keyframe_insert("energy", frame=fr(t_))
# cars 0-2: men doing maintenance (tool carts, one crouched)
workers = []
for k, (av, clip) in enumerate((("Construction_Male_02", "m_work_mid"), ("Construction_Male_03", "m_crouch_idle"), ("Construction_Male_01", "m_idle_look_around_01"))):
    wk = person(av, loc=Vector((CARX[k] + 0.15, 0.1, ZS)), rot_z=math.radians((-35, 25, -15)[k]))
    animate(wk, clip, start=1)
    ph.model("tool_cart", loc=Vector((CARX[k] - 0.45, 0.35, ZS)), rot_z=math.radians(90), scale=0.7, fallback=(0.9, 0.53, 0.68), fallback_color="#b23a2a")
    blinks(wk, [fr(t_) for t_ in (24.8, 25.9, 27.0, 28.4)])
    workers.append(wk)
# the man in car 30: rides up, looks up at the blink, presses, waits, rings, paces, pries, bangs the hatch,
# sits, smokes, lies down, gets up when the voice comes
nw = person("Business_Male_06", loc=C30 + Vector((-0.1, 0.15, 0)), rot_z=math.radians(-12))
nw["root"].parent = CR; nw["root"].location = Vector((-0.1, 0.15, 0))
animate(nw, "m_idle_neutral_01", start=1)
animate(nw, "m_idle_look_around_02", start=fr(c[11]) - 4, blend=6)
animate(nw, "m_idle_nervous_01", start=fr(c[13]) - 2, blend=4)
animate(nw, "m_knock_door", start=fr(c[14]) - 6, blend=6, trim=(10, 80))
animate(nw, "m_idle_waiting_01", start=fr(c[16]) - 4, blend=8)
animate(nw, "m_knock_door", start=fr(c[17]) - 4, blend=6, trim=(10, 80))
cmu.animate_cmu(nw, "143_29", start=fr(c[20]) - 6, frames=fr(c[22]) - fr(c[20]) + 6, trim=1.0, root_motion=False, blend=6)
animate(nw, "m_try_door_outwards", start=fr(c[22]) - 4, blend=6)
# he steps up to the doors to pry them, and back afterwards (both moves happen off camera)
keys(nw["root"], "location", [(0, Vector((-0.1, 0.15, 0))), (c[21] + 0.2, Vector((-0.1, 0.15, 0))), (c[21] + 0.3, Vector((0.0, -0.28, 0))),
                              (c[28] + 0.2, Vector((0.0, -0.28, 0))), (c[28] + 0.3, Vector((-0.05, 0.1, 0)))])
cmu.animate_cmu(nw, "82_16", start=fr(c[25]) - 6, frames=fr(c[27]) - fr(c[25]) + 8, trim=1.0, root_motion=False, blend=8)
cmu.animate_cmu(nw, "82_05", start=fr(c[28]), frames=fr(c[34]) - fr(c[28]), trim=11.0, root_motion=False, blend=6)
cmu.animate_cmu(nw, "80_28", start=fr(c[34]) - 8, frames=fr(30.5) - fr(c[34]) + 8, trim=1.6, root_motion=False, blend=4)
# while the camera is on the cigarette butts, turn him so he lies with his head toward the intercom corner:
# when the voice comes, he lifts his face toward it (and the camera has room in front of his face)
keys(nw["root"], "rotation_euler", [(30.42, math.radians(-12)), (30.47, math.radians(-12 + 168))], idx=2)
cmu.animate_cmu(nw, "113_08", start=fr(30.3), frames=fr(c[40]) - fr(30.3), trim=1.0, speed=1.6, root_motion=False, blend=6)
cmu.animate_cmu(nw, "113_08", start=fr(c[40]) - 6, frames=fr(DUR) - fr(c[40]) + 6, trim=11.0, root_motion=False, blend=6)
face_keys(nw, "AK_03_BrowInnerUp", [(1, 0.2), (fr(c[11]), 0.2), (fr(c[11]) + 8, 0.75), (fr(c[17]), 0.9), (fr(c[34]), 0.5), (fr(c[40]), 0.5), (fr(c[40]) + 8, 1.0)])
face_keys(nw, "AK_01_BrowDownLeft", [(1, 0.0), (fr(c[22]), 0.0), (fr(c[22]) + 6, 0.7), (fr(c[27]), 0.7), (fr(c[27]) + 8, 0.0)])
face_keys(nw, "AK_02_BrowDownRight", [(1, 0.0), (fr(c[22]), 0.0), (fr(c[22]) + 6, 0.7), (fr(c[27]), 0.7), (fr(c[27]) + 8, 0.0)])
face_keys(nw, "AK_30_MouthFrownLeft", [(1, 0.3), (fr(c[34]), 0.3), (fr(c[34]) + 10, 0.6)]); face_keys(nw, "AK_31_MouthFrownRight", [(1, 0.3), (fr(c[34]), 0.3), (fr(c[34]) + 10, 0.6)])
face_keys(nw, "AK_17_EyeLookUpLeft", [(1, 0), (fr(c[40]), 0), (fr(c[40]) + 6, 0.7)]); face_keys(nw, "AK_18_EyeLookUpRight", [(1, 0), (fr(c[40]), 0), (fr(c[40]) + 6, 0.7)])
blinks(nw, [fr(t_) for t_ in (8.9, 10.9, 12.2, 13.6, 15.2, 16.8, 18.3, 19.9, 21.6, 23.5, 27.8, 29.6, 30.6, c[41] + 0.4)])
# eyes shut while he lies on the floor; the voice wakes him ("woke him up:")
for k_ in ("AK_09_EyeBlinkLeft", "AK_10_EyeBlinkRight"):
    face_keys(nw, k_, [(fr(31.4), 0), (fr(31.7), 1), (fr(c[40]) + 3, 1), (fr(c[40]) + 7, 0)])
cig_car = cigarette(nw, "cig_car"); show([cig_car] + list(cig_car.children), [(c[34] - 0.3, 30.6)])
butt_m = material("butt", "#e8e2d0", 0.7); filt_m = material("butt_filt", "#c8843a", 0.6); ash_m = material("butt_ash", "#2a2622", 0.9)
butts = []
for i in range(9):
    b = cyl("butt", 0.0048, 0.012, Vector((random.uniform(-0.6, 0.6), random.uniform(-0.5, 0.5), 0.004)), butt_m, verts=10,
            rot=(math.pi / 2, 0, random.uniform(0, math.pi))); b.parent = CR; butts.append(b)
    fl = cyl("butt_filter", 0.0049, 0.02, Vector((0, 0, 0.016)), filt_m, verts=10); fl.parent = b
    ash = cyl("butt_ash", 0.0046, 0.002, Vector((0, 0, -0.007)), ash_m, verts=10); ash.parent = b
# (placed next to him once F is known, below; they appear one by one during "every cigarette he had")

# =====================================================================================
# CAMERA: one dict per framing (see engine/director.py). Targets in world space.
# =====================================================================================
def head_at(p, t, up=0.0):
    """World position of a person's head at time t (evaluated from the finished animation)."""
    sc.frame_set(fr(t)); bpy.context.view_layer.update()
    h = p["arm"].matrix_world @ p["arm"].pose.bones["Bip01 Head"].head
    return Vector((h.x, h.y, h.z + up))


def face_at(p, t, up=0.0):
    """Head position and the azimuth a camera needs to be in front of the face, at time t."""
    sc.frame_set(fr(t)); bpy.context.view_layer.update()
    M = p["arm"].matrix_world @ p["arm"].pose.bones["Bip01 Head"].matrix
    f = M.to_3x3().normalized() @ Vector((0, 1, 0))
    h = M.translation
    return Vector((h.x, h.y, h.z + up)), math.degrees(math.atan2(f.x, -f.y))


def _pile():
    # back-right corner: he stands mid-car while smoking and later lies along x with his feet near (0.6, 0)
    return C30 + Vector((0.48, 0.42, 0.004))


def az_in(h, centre=None):
    """Azimuth that puts the camera between h and the middle of car 30 (open space, not the wall)."""
    d = (centre or C30) - h
    return math.degrees(math.atan2(d.x, -d.y))


F = {}
for nm, pp, tt, up in (("e1", nw_ext, c[1] + 0.6, -0.25), ("e2", nw_ext, c[2] + 0.5, 0.03), ("e5", nw_ext, c[5] + 0.35, -0.3), ("e7", nw_ext, c[7] + 0.35, 0.0),
                       ("l3", nw_lb, c[3] + 0.4, -0.2), ("l42", nw_lb, c[42] + 0.45, -0.15), ("m38", mt, c[38] + 0.5, -0.3), ("m39", mt, c[39] + 0.4, 0.02)):
    F[nm] = face_at(pp, tt, up)
for i in (11, 12, 13, 16, 17, 20, 23, 25, 26, 32, 34, 35, 36, 37, 38, 40, 41):
    F[i] = face_at(nw, (c[i] + c[i + 1]) / 2)
PILE = _pile()
if os.environ.get("E41_PROBE"):
    for tt in (c[40] + 0.4, c[41] + 0.3, c[41] + 0.65, c[41] + 1.0):
        sc.frame_set(fr(tt)); bpy.context.view_layer.update()
        P = {b: tuple(round(v, 2) for v in (nw["arm"].matrix_world @ nw["arm"].pose.bones[b].matrix).translation - C30)
             for b in ("Bip01 Head", "Bip01 Pelvis", "Bip01 L Foot", "Bip01 R Foot", "Bip01 R Hand")}
        print("PROBE", round(tt, 2), P)
    print("PROBE pile", tuple(round(v, 2) for v in PILE - C30))
rng = random.Random(7)
for k_, b in enumerate(butts):
    b.location = PILE - C30 + Vector((rng.uniform(-0.09, 0.09), rng.uniform(-0.09, 0.09), 0))
    show([b] + list(b.children), [(c[35] + 0.15 + k_ * (c[36] - c[35] - 0.3) / len(butts), DUR + 1)])
B30 = ((CARX[3] - 0.72, -0.64, ZS + 0.12), (CARX[3] + 0.72, 0.64, ZS + 2.3))
LBB = ((L0.x - 8.6, -6.0, 0.3), (L0.x + 8.6, 6.0, 5.2))
E1 = head_at(nw_ext, c[1] + 0.6, -0.25); E2 = head_at(nw_ext, c[2] + 0.5, 0.03); E5 = head_at(nw_ext, c[5] + 0.35, -0.3)
E7 = head_at(nw_ext, c[7] + 0.35, 0.0)
H32 = head_at(nw, c[32] + 0.35, -0.2); H34 = head_at(nw, c[34] + 0.3); H35 = head_at(nw, c[35] + 0.6, 0.02)
H36 = head_at(nw, c[36] + 0.4); H40 = head_at(nw, c[40] + 0.45); H41 = head_at(nw, c[41] + 0.6)
M38 = head_at(mt, c[38] + 0.5, -0.3); M39 = head_at(mt, c[39] + 0.4, 0.02)
sc.frame_set(1)
HEAD = C30 + Vector((-0.1, 0.12, 1.62)); PANEL = C30 + Vector((0.78, -0.48, 1.25)); ALARM = C30 + Vector((0.77, -0.455, 1.0))
DOORS = C30 + Vector((0, -0.7, 1.4)); HATCH = C30 + Vector((0, 0.1, 2.4)); DOME = C30 + Vector((-0.7, 0.62, 2.36))
FLOOR = C30 + Vector((-0.1, 0.1, 0.25)); BELL = C30 + Vector((0.45, 0.2, 2.65))
LB = L0
D = director
S = [
    # scene 1: street at night
    dict(target=(0, 6, 34), dist=70, az=12, el=4, lens=22, move="rise", dir=1, speed=0.10, fstop=11),
    dict(target=F["e1"][0], dist=2.6, az=F["e1"][1] - 28, el=2, lens=32, move="orbit", dir=1),
    dict(target=F["e2"][0], dist=0.95, az=F["e2"][1] + 20, el=0, lens=45, move="orbit", dir=1, fstop=3.5),
    # scene 2: lobby, Sunday (flash-forward)
    dict(target=F["l3"][0], dist=3.0, az=F["l3"][1], el=4, lens=30, move="push", whip=True, bounds=LBB),
    dict(target=CLOCK + Vector((0, -0.05, 0)), dist=2.4, az=8, el=-6, lens=40, move="orbit", dir=-1),
    # scene 3: street, Friday night
    dict(target=F["e5"][0], dist=6.0, az=F["e5"][1] - 35, el=6, lens=26, move="orbit", dir=1, whip=True),
    dict(target=CLK + Vector((0, -0.1, 3.75)), dist=2.2, az=-10, el=-8, lens=38, move="orbit", dir=1),
    dict(target=F["e7"][0], dist=1.9, az=F["e7"][1] - 20, el=-20, lens=20, move="rise", dir=1),
    dict(target=(0, 6, 150), dist=90, az=170, el=-25, lens=24, move="rise", dir=1, speed=0.12, fstop=11),
    # scene 4: shaft cutaway, then inside car 30
    dict(target=C30 + Vector((0, 0, -2.4)), dist=7.5, az=-8, el=2, lens=24, move="rise", dir=1, speed=0.35, whip=True, fstop=8),
    dict(target=C30 + Vector((0, 0, 1.2)), dist=7.0, az=-6, el=2, lens=24, move="rise", dir=1, speed=0.25, fstop=8),
    dict(target=F[11][0], dist=0.9, az=F[11][1] - 35, el=4, lens=20, move="orbit", dir=1, whip=True, bounds=B30),
    dict(target=F[12][0], dist=0.6, az=F[12][1] - 12, el=0, lens=32, move="push", bounds=B30),
    dict(target=F[13][0] + Vector((0, 0, -0.1)), dist=0.85, az=F[13][1] - 45, el=6, lens=20, move="orbit", dir=-1, bounds=B30),
    dict(target=PANEL, dist=0.65, az=-125, el=8, lens=24, move="truck", dir=1, bounds=B30),
    dict(target=PANEL + Vector((0, 0.03, -0.12)), dist=0.32, az=-105, el=4, lens=35, move="push", bounds=B30),
    dict(target=F[16][0], dist=0.7, az=F[16][1] + 25, el=2, lens=30, move="orbit", dir=-1, bounds=B30),
    dict(target=F[17][0] + Vector((0, 0, -0.08)), dist=0.95, az=F[17][1] - 30, el=6, lens=22, move="orbit", dir=1, bounds=B30),
    dict(target=ALARM + Vector((0, 0, 0.05)), dist=0.38, az=-100, el=6, lens=35, move="push", fstop=8, bounds=B30),
    dict(target=BELL, dist=1.1, az=-30, el=25, lens=24, move="orbit", dir=1, whip=True),
    dict(target=F[20][0], dist=0.85, az=F[20][1] - 20, el=6, lens=20, move="orbit", dir=-1, whip=True, bounds=B30),
    dict(target=LB + Vector((DOORX[CAR30] - 0.5, 6.0, 1.5)), dist=7.5, az=-25, el=8, lens=24, move="orbit", dir=1, whip=True),
    dict(target=C30 + Vector((0, -0.42, 1.42)), dist=0.66, az=-100, el=4, lens=18, move="orbit", dir=1, whip=True, bounds=B30),
    dict(target=C30 + Vector((0, -0.74, 1.25)), dist=0.31, az=0, el=2, lens=12, move="push", speed=0.12, fstop=8, whip=True),
    dict(target=Vector((CARX[3], -1.165, ZS + 1.56)), dist=0.36, az=180, el=0, lens=15, move="push", speed=0.15, fstop=8, whip=True),
    dict(target=F[25][0] + Vector((0, 0, 0.2)), dist=0.9, az=F[25][1] - 20, el=-35, lens=18, move="orbit", dir=1, bounds=B30, whip=True),
    dict(target=HATCH + Vector((0, 0, -0.55)), dist=1.0, az=30, el=-30, lens=18, move="orbit", dir=1, bounds=B30),
    dict(target=DOME + Vector((0.04, -0.04, -0.03)), dist=0.6, az=35, el=-30, lens=28, move="orbit", dir=-1, fstop=4, bounds=B30),
    # scene 5: the monitors, then the shaft cutaway
    dict(target=MON[3], dist=0.6, az=0, el=0, lens=40, move="push", whip=True),
    dict(target=(MON[0] + MON[3]) / 2, dist=1.6, az=8, el=6, lens=32, move="pull"),
    dict(target=Vector((CARX[0], 0, ZS + 1.3)), dist=3.4, az=-10, el=4, lens=26, move="truck", dir=1, speed=0.22, whip=True),
    dict(target=Vector((CARX[2] + 0.15, 0.1, ZS + 1.15)), dist=3.0, az=8, el=4, lens=26, move="truck", dir=1, speed=0.18),
    dict(target=F[32][0] + Vector((0, 0, -0.2)), dist=2.4, az=-8, el=6, lens=28, move="push"),
    dict(target=Vector((CARX[1] + 1.2, 0, ZS + 1.2)), dist=9.0, az=-4, el=4, lens=26, move="pull", fstop=8),
    # scene 6: inside car 30, the hours
    dict(target=F[34][0], dist=0.9, az=F[34][1] - 30, el=2, lens=22, move="orbit", dir=1, whip=True, bounds=B30),
    dict(target=PILE + Vector((0, 0, 0.03)), dist=0.5, az=-8, el=30, lens=30, move="push", fstop=4, bounds=B30),
    dict(target=F[36][0], dist=1.2, az=F[36][1] - 40, el=40, lens=20, move="orbit", dir=1, bounds=B30),
    dict(target=C30 + Vector((0.12, -0.05, 0.15)), dist=1.4, az=20, el=68, lens=16, move="push", dir=1, speed=0.15, bounds=B30),
    # scene 7: lobby, Sunday afternoon
    dict(target=F[38][0], dist=0.6, az=F[38][1], el=62, lens=24, move="push", bounds=B30),
    dict(target=C30 + Vector((0.776, -0.455, 1.135)), dist=0.32, az=-90, el=5, lens=30, move="push", fstop=8, whip=True, bounds=B30),
    dict(target=F[40][0], dist=0.6, az=F[40][1], el=40, lens=22, move="push", whip=True, bounds=B30),
    dict(target=F[41][0], dist=0.55, az=F[41][1], el=10, lens=22, move="push", bounds=B30),
    dict(target=F["l42"][0], dist=3.2, az=F["l42"][1] - 15, el=4, lens=26, move="orbit", dir=1, whip=True, bounds=LBB),
    dict(target=LB + Vector((DOORX[CAR30], 7.2, 1.3)), dist=2.4, az=0, el=6, lens=26, move="push", fstop=4),
]
assert len(S) == len(c) - 1, (len(S), len(c) - 1)
for i, s_ in enumerate(S):
    s_["t0"], s_["t1"] = c[i], c[i + 1]
    s_["target"] = tuple(s_["target"])
cam, aim, foc = camera(lens=30, fstop=5.6)
cam.data.clip_start = 0.02; cam.data.clip_end = 2000
FR = D.apply(cam, aim, foc, S, FPS, NF)
if os.environ.get("E41_PROBE"):
    # how fast the picture drifts in each framing: camera travel per second over the frame height at the target
    import statistics
    for i_, s_ in enumerate(S):
        f0_, f1_ = fr(s_["t0"]) + 3, fr(s_["t1"]) - 3
        sp = []
        for f_ in range(f0_, max(f0_ + 1, f1_)):
            p0_, a0_, l0_ = FR[f_ - 1][:3]; p1_, a1_, _ = FR[f_][:3]
            Hh = (a0_ - p0_).length * 24.0 / l0_
            ang = (a1_ - p1_).normalized().angle((a0_ - p0_).normalized(), 0.0)
            sp.append(((p1_ - p0_).length + ang * (a0_ - p0_).length) / max(Hh, 1e-3) * FPS)
        print("DRIFT", i_, round(statistics.median(sp), 3) if sp else None)
# the jolt when it stops
for i in range(int(0.3 * FPS)):
    f_ = fr(c[13]) + i
    pos, *_ = FR[f_ - 1]
    amp = 0.02 * (1 - i / (0.3 * FPS))
    cam.location = pos + Vector((random.uniform(-amp, amp), random.uniform(-amp, amp), random.uniform(-amp, amp)))
    cam.keyframe_insert("location", frame=f_)

if a.look:
    # debug: python3 video.py --look cx cy cz tx ty tz t lens
    cx, cy, cz, tx, ty, tz, tt, ln = a.look
    for o_ in (cam, aim, foc):
        o_.animation_data_clear()
    cam.data.animation_data_clear()
    cam.location = (cx, cy, cz); aim.location = (tx, ty, tz); foc.location = (tx, ty, tz); cam.data.lens = ln; cam.data.dof.use_dof = False
    sc.frame_set(fr(tt)); sc.render.filepath = f"{OUT}/look.png"; bpy.ops.render.render(write_still=True)
if a.previz:
    sc.render.resolution_x, sc.render.resolution_y = 180, 320
    sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.render.use_motion_blur = False
    cam.data.dof.use_dof = False
    os.makedirs(f"{OUT}/previz", exist_ok=True)
    for f in range(a.f0, (a.f1 or NF) + 1):
        fp = f"{OUT}/previz/f_{f:04d}.png"
        if os.path.exists(fp):
            continue
        sc.frame_set(f); sc.render.filepath = fp; bpy.ops.render.render(write_still=True)
if a.feeds:
    # grainy black-and-white views from a corner camera in each car, for the security monitors
    sc.render.resolution_x, sc.render.resolution_y = 320, 240; sc.cycles.samples = 16; sc.render.use_motion_blur = False
    sc.frame_set(fr(c[29]) + 10)
    fc_d = bpy.data.cameras.new("feedcam"); fc_d.lens = 12; fc = bpy.data.objects.new("feedcam", fc_d); sc.collection.objects.link(fc); sc.camera = fc
    for k in range(4):
        base = Vector((CARX[k], 0, ZS))
        fc.location = base + Vector((-0.7, 0.6, 2.3))
        d_ = (base + Vector((0.2, -0.4, 0.6)) - fc.location); fc.rotation_euler = d_.to_track_quat("-Z", "Y").to_euler()
        for o_ in cars[k]["front"]:
            o_.hide_render = False
        sc.render.filepath = f"{OUT}/feedraw_{k}.png"; bpy.ops.render.render(write_still=True)
if a.chunks:
    a.still = [(c[i] + c[i + 1]) / 2 for i in range(len(c) - 1)]
    if a.only:
        a.still = [a.still[i] for i in a.only]
if a.still:
    os.makedirs(f"{OUT}/prev", exist_ok=True)
    for t_ in a.still:
        f = fr(t_); sc.frame_set(f); sc.render.filepath = f"{OUT}/prev/s_{f:04d}.png"
        t0 = time.time(); bpy.ops.render.render(write_still=True); print("STILL", f, round(time.time() - t0, 1), flush=True)
if a.anim:
    os.makedirs(f"{OUT}/frames", exist_ok=True)
    for f in range(a.f0 + a.offset, (a.f1 or NF) + 1, a.every):
        fp = f"{OUT}/frames/f_{f:04d}.png"
        if os.path.exists(fp):
            continue
        sc.frame_set(f); sc.render.filepath = fp
        t0 = time.time(); bpy.ops.render.render(write_still=True); print("FRAME", f, round(time.time() - t0, 1), flush=True)
