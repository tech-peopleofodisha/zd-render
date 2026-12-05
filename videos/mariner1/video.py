"""Full video: Mariner 1 (1962), 27.9 s, 31 framings, 5 sets, 3 people.
python3 -I full/video.py --still T [T ...] [--pct 50] [--samples 6]
python3 -I full/video.py --chunks            (one preview still in the middle of every caption chunk)
python3 -I full/video.py --anim [--f0 1 --f1 837]
"""
import sys, os, math, json, time, argparse, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import bpy
from mathutils import Vector
from zd3 import *

ap = argparse.ArgumentParser()
ap.add_argument("--still", nargs="*", type=float); ap.add_argument("--chunks", action="store_true"); ap.add_argument("--anim", action="store_true")
ap.add_argument("--pct", type=int, default=100); ap.add_argument("--samples", type=int, default=8)
ap.add_argument("--res", type=int, default=720); ap.add_argument("--f0", type=int, default=1); ap.add_argument("--f1", type=int, default=0)
ap.add_argument("--only", nargs="*", type=int)
ap.add_argument("--every", type=int, default=1); ap.add_argument("--offset", type=int, default=0)
a = ap.parse_args()

OUT = os.environ.get("ZD_OUT", HERE)
os.makedirs(OUT, exist_ok=True)
T = json.load(open(f"{HERE}/timing.json"))
FPS = 30; DUR = T["dur"]; NF = int(round(DUR * FPS))
c = [ch["t0"] for ch in T["chunks"]] + [DUR]
fr = lambda t: int(round(t * FPS)) + 1

sc = reset(fps=FPS, res=(a.res, a.res * 16 // 9), samples=a.samples)
sc.render.resolution_percentage = a.pct
sc.frame_start, sc.frame_end = 1, NF
sc.view_settings.exposure = -1.8
sc.view_settings.look = "AgX - Punchy"
sc.render.motion_blur_shutter = 0.25
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
random.seed(11)

# ---------------- world: a sky the camera sees, soft even light for everything else
w = sc.world; nt = w.node_tree; nt.nodes.clear()
o_ = nt.nodes.new("ShaderNodeOutputWorld"); mix = nt.nodes.new("ShaderNodeMixShader"); lp = nt.nodes.new("ShaderNodeLightPath")
b1 = nt.nodes.new("ShaderNodeBackground"); b1.inputs[0].default_value = hexrgb("#cfe3f5"); b1.inputs[1].default_value = 0.5
b2 = nt.nodes.new("ShaderNodeBackground"); b2.inputs[1].default_value = 1.6
tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); rp = nt.nodes.new("ShaderNodeValToRGB")
rp.color_ramp.elements[0].position = 0.42; rp.color_ramp.elements[0].color = hexrgb("#d9e9f4")
rp.color_ramp.elements[1].position = 0.80; rp.color_ramp.elements[1].color = hexrgb("#3f86d2")
mp = nt.nodes.new("ShaderNodeMapRange"); mp.inputs["From Min"].default_value = -1; mp.inputs["From Max"].default_value = 1
nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], mp.inputs["Value"]); nt.links.new(mp.outputs["Result"], rp.inputs["Fac"])
nt.links.new(rp.outputs["Color"], b2.inputs[0])
nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); nt.links.new(b1.outputs[0], mix.inputs[1]); nt.links.new(b2.outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], o_.inputs[0])


def show(objs, spans):
    """Render objs only inside the (t0, t1) spans."""
    for ob in objs:
        ob.hide_render = True; ob.keyframe_insert("hide_render", frame=0)
        for t0, t1 in spans:
            ob.hide_render = False; ob.keyframe_insert("hide_render", frame=fr(t0))
            ob.hide_render = True; ob.keyframe_insert("hide_render", frame=fr(t1))


def key(ob, path, val, t, idx=-1):
    setattr(ob, path, val); ob.keyframe_insert(path, frame=fr(t), index=idx)


def lumpy(ob, strength=0.3, scale=0.8):
    tex = bpy.data.textures.new("lump", "CLOUDS"); tex.noise_scale = scale
    md = ob.modifiers.new("lump", "DISPLACE"); md.texture = tex; md.strength = strength
    return ob


def pop(ob, t, s=1.0, out=None):
    for t_, s_ in ((0, 0.0), (t, 0.0), (t + 0.12, 1.2 * s), (t + 0.22, s)):
        ob.scale = (s_, s_, s_); ob.keyframe_insert("scale", frame=fr(t_))
    if out is not None:
        for t_, s_ in ((out, s), (out + 0.12, 0.0)):
            ob.scale = (s_, s_, s_); ob.keyframe_insert("scale", frame=fr(t_))


# =====================================================================================
# SET 1: the office (origin)
# =====================================================================================
room = blue_room(w=6, d=6, h=3.0, wall="#1a68b8")
for nm in ("win_fr_v.002", "win_fr_mid", "sky"):
    if nm in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[nm], do_unlink=True)
tw = wood("desk", "#9a6a3e", "#5a3519", 4)
box("desk_top", (1.4, 0.75, 0.05), (0.3, 0.45, 0.95), tw, bevel=0.008)
for x in (-0.33, 0.93):
    for y in (0.13, 0.77):
        box("leg", (0.05, 0.05, 0.93), (x, y, 0.465), tw)
paper = plane("paper", (0.42, 0.30), (0.2765, 0.549, 0.977), image_mat("paper", f"{HERE}/paper.png", 0.7), rot=(0, 0, math.radians(4)))
R = Vector((0.2765 - 0.0565, 0.549 + 0.0006, 0.977))
plane("sheet2", (0.21, 0.297), (0.72, 0.42, 0.9775), material("sheet", "#f3f1e8", 0.7), rot=(0, 0, math.radians(-8)))
box("sheets", (0.21, 0.297, 0.012), (0.75, 0.68, 0.981), material("sheets", "#efede4", 0.7))
cyl("pencil", 0.0045, 0.17, (0.02, 0.63, 0.9815), material("pencil", "#e8b923", 0.45), verts=6, rot=(0, math.radians(90), math.radians(28)))
box("cal_base", (0.18, 0.09, 0.025), (-0.22, 0.24, 0.9875), material("calb", "#3a3f46", 0.5), bevel=0.004)
plane("cal_page", (0.16, 0.18), (-0.22, 0.255, 1.085), image_mat("calendar", f"{HERE}/calendar.png", 0.5), rot=(math.radians(78), 0, 0))
box("cal_back", (0.162, 0.004, 0.18), (-0.22, 0.272, 1.083), material("calbk", "#d8d8d2", 0.6), rot=(math.radians(-12), 0, 0))
metal = material("lampmetal", "#2d3a44", 0.35, 0.6)
cyl("lamp_base", 0.075, 0.02, (0.88, 0.72, 0.985), metal); cyl("lamp_stem", 0.01, 0.38, (0.88, 0.72, 1.17), metal)
cyl("lamp_shade", 0.1, 0.13, (0.83, 0.66, 1.33), material("shade", "#1f6e57", 0.4), r2=0.035, rot=(math.radians(-25), math.radians(20), 0))
cyl("lamp_bulb", 0.025, 0.04, (0.81, 0.64, 1.29), material("bulb", "#fff3d6", 0.3, emit="#ffe2a8", emit_strength=12))
cyl("mug", 0.042, 0.1, (0.82, 0.25, 1.025), material("mug", "#f4f4f0", 0.25))
cyl("coffee", 0.038, 0.002, (0.82, 0.25, 1.07), material("coffee", "#3b2416", 0.1))
cyl("pot", 0.18, 0.36, (-2.45, 2.45, 0.18), material("pot", "#c46a3c", 0.7), r2=0.14)
leaf = material("leaf", "#2f7a3a", 0.45)
for i in range(11):
    ang = i * 2.4; tilt = random.uniform(0.35, 0.9); L = random.uniform(0.45, 0.7)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(-2.45 + math.cos(ang) * 0.18, 2.45 + math.sin(ang) * 0.18, 0.62 + L * 0.35))
    lf = bpy.context.object; lf.scale = (0.09, L * 0.5, 0.012); lf.rotation_euler = (tilt, 0, ang + math.pi / 2); assign(lf, leaf); bpy.ops.object.shade_smooth()
box("frame", (0.9, 0.03, 0.65), (-1.0, 2.93, 1.75), material("frameblk", "#2b2b2b", 0.5))
box("frame_in", (0.82, 0.02, 0.57), (-1.0, 2.915, 1.75), material("chart", "#f2efe6", 0.6))

# the 1962 computer against the back wall
CX, CY = 1.75, 2.55
cab = material("cabinet", "#5f7f86", 0.4, 0.2)
box("comp_body", (1.1, 0.6, 1.9), (CX, CY, 0.95), cab, bevel=0.015)
box("comp_panel", (0.95, 0.02, 0.5), (CX, CY - 0.31, 0.75), material("panel", "#20282c", 0.4))
reels = []
for dx in (-0.25, 0.25):
    r_ = cyl("reel", 0.17, 0.03, (CX + dx, CY - 0.32, 1.45), material("reel" + str(dx), "#d9d4c4", 0.35), rot=(math.pi / 2, 0, 0))
    cyl("reel_hub", 0.05, 0.035, (CX + dx, CY - 0.325, 1.45), metal, rot=(math.pi / 2, 0, 0))
    sp = box("reel_spoke", (0.3, 0.036, 0.03), (CX + dx, CY - 0.322, 1.45), metal)
    sp.parent = r_; sp.matrix_parent_inverse = r_.matrix_world.inverted(); reels.append(r_)
lights = []
for i in range(8):
    for j in range(3):
        m_ = material(f"led{i}{j}", "#101010", 0.3, emit="#ffd24a", emit_strength=6.0)
        box("led", (0.05, 0.012, 0.05), (CX - 0.385 + i * 0.11, CY - 0.325, 0.9 - j * 0.14), m_); lights.append(m_)
T_OVER = c[25]
for m_ in lights:                        # blinking lamps; they turn red and frantic when it "overreacts"
    b_ = m_.node_tree.nodes["Principled BSDF"]
    for f_ in range(fr(c[23]) - 10, fr(c[26]) + 10, 4):
        hot = f_ >= fr(T_OVER)
        b_.inputs["Emission Strength"].default_value = random.choice([0.2, 7.0, 7.0] if not hot else [9.0, 14.0, 1.0])
        b_.inputs["Emission Strength"].keyframe_insert("default_value", frame=f_)
        b_.inputs["Emission Color"].default_value = hexrgb("#ff2a1a" if hot else "#ffd24a")
        b_.inputs["Emission Color"].keyframe_insert("default_value", frame=f_)
for k_, r_ in enumerate(reels):
    r_.rotation_mode = "XYZ"
    for t_, ang in ((c[23] - 0.5, 0), (T_OVER, 6 * (1 if k_ else -1)), (c[26] + 0.3, 40 * (1 if k_ else -1))):
        r_.rotation_euler = (math.pi / 2, ang, 0); r_.keyframe_insert("rotation_euler", frame=fr(t_))

studio_lights(target=(0.3, 0.6, 1.2), key=550, fill=200, rim=400)

# people in the office
eng = person("Business_Male_06", loc=(0.3, 1.0, 0), rot_z=0)
animate(eng, "m_work_table", start=1, trim=(60, 260))
animate(eng, "m_work_table", start=fr(c[15]) - 12, trim=(60, 60 + fr(c[23]) - fr(c[15]) + 10))
animate(eng, "m_idle_scratch_head_01", start=fr(c[23]), blend=10)
animate(eng, "m_gestic_listen_sad_01", start=fr(c[28]) - 6, blend=10)
face_keys(eng, "AK_03_BrowInnerUp", [(1, 0.25), (fr(c[28]), 0.25), (fr(c[28]) + 10, 0.8)])
face_keys(eng, "AK_11_EyeLookDownLeft", [(1, 0.35)]); face_keys(eng, "AK_12_EyeLookDownRight", [(1, 0.35)])
blinks(eng, [fr(t_) for t_ in (0.7, 2.1, 3.45, 5.2, 14.6, 16.0, 17.9, 19.6, 21.2, 23.0, 25.0, 26.6)])
inv = person("Business_Male_04", loc=(-0.62, 0.62, 0), rot_z=math.radians(62))
animate(inv, "m_gestic_talk_neutral_01", start=fr(c[15]) - 20)
animate(inv, "m_gestic_shrug_01", start=fr(c[23]) - 4, blend=8)
animate(inv, "m_gestic_thoughtful_01", start=fr(c[28]) - 10, blend=10)
blinks(inv, [fr(t_) for t_ in (14.9, 16.6, 18.4, 20.3, 21.4, 22.6, 24.8, 26.2, 27.3)])
show(inv["meshes"], [(c[15] - 0.4, DUR + 1)])

# graphics in the world: arrow, the missing bar, the hyphen
am = material("arrow", "#f4ecd6", 0.45, emit="#f4ecd6", emit_strength=0.25)
tip = (R.x, R.y + 0.028, R.z + 0.006)
arrow = empty("arrow", tip)
sh_ = box("arrow_shaft", (0.006, 0.006, 0.034), (tip[0], tip[1], tip[2] + 0.018 + 0.017), am, bevel=0.0015)
hd_ = cyl("arrow_head", 0.012, 0.018, (tip[0], tip[1], tip[2] + 0.009), am, verts=24, r2=0.0, rot=(math.pi, 0, 0))
for o in (sh_, hd_):
    o.parent = arrow; o.matrix_parent_inverse = arrow.matrix_world.inverted()
for t_, s_ in ((0, 0), (c[2] + 0.05, 0), (c[2] + 0.17, 1.2), (c[2] + 0.27, 1), (c[4], 1), (c[4] + 0.1, 0),
               (c[20] + 0.05, 0), (c[20] + 0.17, 1.2), (c[20] + 0.27, 1), (c[21] - 0.05, 1), (c[21] + 0.05, 0)):
    arrow.scale = (s_, s_, s_); arrow.keyframe_insert("scale", frame=fr(t_))
barm = material("bar", "#f4ecd6", 0.4, emit="#ffe9a8", emit_strength=1.5)
bar = box("bar", (0.022, 0.0035, 0.003), (R.x + 0.0005, R.y + 0.0215, R.z + 0.003), barm, bevel=0.001, rot=(0, 0, math.radians(4)))
for t_, s_ in ((0, 0), (c[21] + 0.05, 0), (c[21] + 0.2, 1.25), (c[21] + 0.3, 1.0), (c[22] + 0.1, 1.0), (c[22] + 0.2, 1.3), (c[22] + 0.5, 0.0)):
    bar.scale = (s_, s_, s_); bar.keyframe_insert("scale", frame=fr(t_))
HY = (0.3, 0.38, 1.36)
hy = box("hyphen", (0.26, 0.06, 0.06), HY, material("hyphen", "#f4ecd6", 0.4, emit="#f4ecd6", emit_strength=0.5), bevel=0.012)
pop(hy, c[29] + 0.05)
hy.rotation_mode = "XYZ"
for t_, ang in ((c[29], -0.5), (DUR, 0.35)):
    hy.rotation_euler = (0, 0, ang); hy.keyframe_insert("rotation_euler", frame=fr(t_))

# =====================================================================================
# SET 2: launch pad + sky
# =====================================================================================
gm = material("ground", "#a9a37c", 0.95)
_n = gm.node_tree.nodes; _nz = _n.new("ShaderNodeTexNoise"); _nz.inputs["Scale"].default_value = 0.05; _r = _n.new("ShaderNodeValToRGB")
_r.color_ramp.elements[0].color = hexrgb("#7f8f5e"); _r.color_ramp.elements[1].color = hexrgb("#c7bd8f")
gm.node_tree.links.new(_nz.outputs["Fac"], _r.inputs["Fac"]); gm.node_tree.links.new(_r.outputs["Color"], _n["Principled BSDF"].inputs["Base Color"])
plane("ground", (9000, 9000), (-160, 0, -0.02), gm)
plane("sea", (9000, 4000), (-160, 2400, 0.0), material("sea", "#2f6f9f", 0.15))
RX, RY = -79.1, 46.3
white = material("rocket_white", "#e9edf0", 0.35, 0.3); dark = material("rocket_dark", "#3a3d42", 0.5)
rk = empty("rocket", (RX, RY, 2)); rk.rotation_mode = "XYZ"
parts = [cyl("atlas", 1.5, 21, (RX, RY, 12.5), white, verts=48), cyl("atlas_band", 1.52, 0.5, (RX, RY, 18), dark, verts=48),
         cyl("atlas_band2", 1.52, 0.35, (RX, RY, 6), dark, verts=48),
         cyl("agena", 0.76, 7, (RX, RY, 26.5), dark, verts=32), cyl("shroud", 0.8, 4, (RX, RY, 32), white, verts=32, r2=0.08),
         cyl("skirt", 1.7, 2.2, (RX, RY, 2.6), dark, verts=32, r2=1.5)]
for dx, dy in ((1.75, 0), (-1.75, 0)):
    parts.append(cyl("booster", 0.55, 4, (RX + dx, RY + dy, 3.6), white, verts=24))
# flame: bright core fading to transparent along its length
fm = bpy.data.materials.new("flame"); fm.use_nodes = True; n_ = fm.node_tree; n_.nodes.clear()
fo = n_.nodes.new("ShaderNodeOutputMaterial"); fmix = n_.nodes.new("ShaderNodeMixShader"); ftr = n_.nodes.new("ShaderNodeBsdfTransparent")
fem = n_.nodes.new("ShaderNodeEmission"); fem.inputs[1].default_value = 5
ftc = n_.nodes.new("ShaderNodeTexCoord"); fsep = n_.nodes.new("ShaderNodeSeparateXYZ"); fr1 = n_.nodes.new("ShaderNodeValToRGB"); fr2 = n_.nodes.new("ShaderNodeValToRGB")
fr1.color_ramp.elements[0].color = hexrgb("#ff5a12"); fr1.color_ramp.elements[1].color = hexrgb("#fff3c4")
fr2.color_ramp.elements[0].position = 0.05; fr2.color_ramp.elements[0].color = (0, 0, 0, 1); fr2.color_ramp.elements[1].position = 0.75; fr2.color_ramp.elements[1].color = (1, 1, 1, 1)
fnz = n_.nodes.new("ShaderNodeTexNoise"); fnz.inputs["Scale"].default_value = 3.0; fmul = n_.nodes.new("ShaderNodeMath"); fmul.operation = "MULTIPLY"
n_.links.new(ftc.outputs["Generated"], fsep.inputs[0]); n_.links.new(fsep.outputs["Z"], fr1.inputs["Fac"]); n_.links.new(fsep.outputs["Z"], fr2.inputs["Fac"])
n_.links.new(fr1.outputs["Color"], fem.inputs[0]); n_.links.new(fr2.outputs["Color"], fmul.inputs[0]); n_.links.new(fnz.outputs["Fac"], fmul.inputs[1])
fmul2 = n_.nodes.new("ShaderNodeMath"); fmul2.operation = "MULTIPLY"; fmul2.inputs[1].default_value = 2.2; fmul2.use_clamp = True
n_.links.new(fmul.outputs[0], fmul2.inputs[0])
n_.links.new(fmul2.outputs[0], fmix.inputs[0]); n_.links.new(ftr.outputs[0], fmix.inputs[1]); n_.links.new(fem.outputs[0], fmix.inputs[2]); n_.links.new(fmix.outputs[0], fo.inputs[0])
flame = cyl("flame", 0.25, 16, (RX, RY, 2 - 8 + 1.2), fm, verts=32, r2=1.5); flame.visible_shadow = False
bpy.ops.object.light_add(type="POINT", location=(RX, RY, -2)); fl_l = bpy.context.object; fl_l.data.color = (1.0, 0.6, 0.3); fl_l.data.shadow_soft_size = 2
for o in parts + [flame, fl_l]:
    o.parent = rk; o.matrix_parent_inverse = rk.matrix_world.inverted()
box("pad", (14, 14, 2), (RX, RY, 1), material("pad", "#8e8f8c", 0.8))
tower = material("tower", "#c8492e", 0.6)
for dx in (-1.2, 1.2):
    for dy in (-1.2, 1.2):
        box("tw_leg", (0.35, 0.35, 38), (RX + 6 + dx, RY + dy, 21), tower)
for z in range(4, 40, 4):
    box("tw_rung", (2.8, 2.8, 0.25), (RX + 6, RY, z), tower)
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(-120)))
sun = bpy.context.object; sun.data.energy = 3.0; sun.data.angle = math.radians(4)

T_IGN = c[6]; T_SKY = c[8]; T_BOOM = c[14] + 0.2
SKY1 = Vector((RX, RY, 1500)); SKY2 = Vector((RX + 60, RY, 2100)); EXP = Vector((RX + 30, RY + 10, 2600))


def rocket(t):
    """-> (position, tilt_y, tilt_x, visible, burning)"""
    if t < T_IGN:
        return Vector((RX, RY, 2)), 0, 0, True, False
    if t < T_SKY:
        return Vector((RX, RY, 2 + 0.5 * 26 * (t - T_IGN) ** 2)), 0, 0, True, True
    if t < c[12]:
        u = t - T_SKY; g = min(1.0, u / (c[12] - T_SKY))
        return SKY1 + Vector((14 * g * g * math.sin(2.6 * u), 5 * g * math.sin(1.7 * u + 1), 48 * u)), 0.55 * g * g * math.cos(2.6 * u) + 0.35 * g * g, 0.2 * g * math.sin(1.7 * u), True, True
    if c[14] <= t < T_BOOM:
        u = t - c[14]
        return EXP + Vector((40 * u, 0, 30 * u)), 0.95, 0.2, True, True
    if c[26] <= t < c[28]:
        u = t - c[26]; g = u / (c[28] - c[26])
        return SKY2 + Vector((18 * math.sin(3.2 * u) + 30 * g * g, 6 * math.sin(2.1 * u), 46 * u)), 0.3 + 0.75 * g + 0.3 * math.cos(3.2 * u), 0.25 * math.sin(2.1 * u), True, True
    return Vector((RX, RY, -200)), 0, 0, False, False


for o in parts:
    o.hide_render = False; o.keyframe_insert("hide_render", frame=0)
for f_ in range(1, NF + 2):
    t_ = (f_ - 1) / FPS
    p_, ty, tx, vis, burn = rocket(t_)
    rk.location = p_; rk.rotation_euler = (tx, ty, 0)
    rk.keyframe_insert("location", frame=f_); rk.keyframe_insert("rotation_euler", frame=f_)
    s_ = (random.uniform(0.85, 1.15), random.uniform(0.85, 1.15), random.uniform(0.8, 1.2)) if burn else (0, 0, 0)
    flame.scale = s_; flame.keyframe_insert("scale", frame=f_)
    fl_l.data.energy = 1.2e5 * random.uniform(0.7, 1.2) if burn else 0; fl_l.data.keyframe_insert("energy", frame=f_)
    for o in parts:
        if o.hide_render == vis:
            o.hide_render = not vis; o.keyframe_insert("hide_render", frame=f_)
# pad smoke
sm = material("smoke", "#d9d6cf", 1.0)
for i in range(14):
    ang = random.uniform(0, 6.28); d_ = random.uniform(4, 16)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(RX, RY, 2.5))
    s = bpy.context.object; assign(s, sm); bpy.ops.object.shade_smooth(); lumpy(s, 0.35, 0.9)
    s.scale = (0, 0, 0); s.keyframe_insert("scale", frame=fr(T_IGN)); s.keyframe_insert("location", frame=fr(T_IGN))
    r_ = random.uniform(3, 6.5); s.scale = (r_, r_, r_ * 0.8); s.location = (RX + math.cos(ang) * d_, RY + math.sin(ang) * d_, 3 + random.uniform(0, 3))
    s.keyframe_insert("scale", frame=fr(T_IGN + 1.3)); s.keyframe_insert("location", frame=fr(T_IGN + 1.6))
# clouds
cm = material("cloud", "#ffffff", 1.0, emit="#ffffff", emit_strength=0.25)
for i in range(30):
    cc = Vector((RX + random.uniform(-260, 260), RY + random.uniform(60, 420), random.uniform(1380, 2900))); r_ = random.uniform(12, 30)
    for k_ in range(6):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=cc + Vector((random.uniform(-1.6, 1.6) * r_, random.uniform(-0.8, 0.8) * r_, random.uniform(-0.25, 0.35) * r_)))
        s = bpy.context.object; q = r_ * random.uniform(0.6, 1.1); s.scale = (q * 1.3, q, q * 0.62); assign(s, cm); bpy.ops.object.shade_smooth()
        s.visible_shadow = False; lumpy(s, 0.3, 0.7)
# explosion
em = material("boom", "#000000", 1.0, emit="#ff7a14", emit_strength=7)
_b = em.node_tree; _nz2 = _b.nodes.new("ShaderNodeTexNoise"); _nz2.inputs["Scale"].default_value = 2.2; _nz2.inputs["Detail"].default_value = 6
_rr = _b.nodes.new("ShaderNodeValToRGB"); _e = _rr.color_ramp.elements; _e[0].position = 0.3; _e[0].color = hexrgb("#7a1204"); _e[1].position = 0.72; _e[1].color = hexrgb("#fff1b8")
_m = _e.new(0.5); _m.color = hexrgb("#ff6a10"); _m2 = _e.new(0.62); _m2.color = hexrgb("#ffb62e")
_b.links.new(_nz2.outputs["Fac"], _rr.inputs["Fac"]); _b.links.new(_rr.outputs["Color"], _b.nodes["Principled BSDF"].inputs["Emission Color"])
em2 = material("boom2", "#000000", 1.0, emit="#ffd070", emit_strength=12)
dk = material("boomsmoke", "#2a2622", 1.0)
EC = EXP + Vector((8, 0, 6))
for i in range(26):
    d = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=EC)
    s = bpy.context.object; assign(s, dk if i % 7 == 6 else em); bpy.ops.object.shade_smooth(); s.visible_shadow = False; lumpy(s, 0.45, 0.6)
    r_ = random.uniform(5, 10)
    for t_, sc_, dist in ((T_BOOM - 0.02, 0, 0), (T_BOOM + 0.18, r_ * 0.8, 10), (T_BOOM + 0.7, r_ * 1.25, 24), (DUR, r_ * 1.5, 40)):
        s.scale = (sc_, sc_, sc_); s.location = EC + d * dist * random.uniform(0.6, 1.0)
        s.keyframe_insert("scale", frame=fr(t_)); s.keyframe_insert("location", frame=fr(t_))
    show([s], [(T_BOOM - 0.05, c[15])])
for i in range(22):
    d = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.6, 1))).normalized()
    s = box("debris", (random.uniform(0.6, 2.4), random.uniform(0.4, 1.2), random.uniform(0.3, 2.5)), EC, white if i % 2 else dark)
    s.rotation_mode = "XYZ"
    for t_, dist in ((T_BOOM, 0), (c[15], random.uniform(60, 130))):
        s.location = EC + d * dist + Vector((0, 0, -12 * (t_ - T_BOOM) ** 2)); s.rotation_euler = (dist * 0.1, dist * 0.07, 0)
        s.keyframe_insert("location", frame=fr(t_)); s.keyframe_insert("rotation_euler", frame=fr(t_))
    show([s], [(T_BOOM, c[15])])
bpy.ops.object.light_add(type="POINT", location=EC); bl = bpy.context.object; bl.data.color = (1, 0.6, 0.25)
for t_, e_ in ((T_BOOM - 0.03, 0), (T_BOOM + 0.1, 5e7), (c[15], 2e6)):
    bl.data.energy = e_; bl.data.keyframe_insert("energy", frame=fr(t_))

# =====================================================================================
# SET 3: range safety room (x = 200)
# =====================================================================================
K = Vector((200, 0, 0))
plane("k_floor", (6, 6), K, material("k_floor", "#2a3138", 0.35))
kw = painted_wall("k_wall", "#22323f")
for nm, size, loc in (("kb", (6, 0.1, 3), (0, 3, 1.5)), ("kl", (0.1, 6, 3), (-3, 0, 1.5)), ("kr", (0.1, 6, 3), (3, 0, 1.5)), ("kf", (6, 0.1, 3), (0, -3, 1.5)), ("kc", (6, 6, 0.1), (0, 0, 3.05))):
    box(nm, size, K + Vector(loc), kw)
kcon = material("console", "#5b6b70", 0.45, 0.3)
box("k_desk", (1.9, 0.75, 0.05), K + Vector((0.3, 0.45, 0.95)), kcon, bevel=0.008)
box("k_base", (1.9, 0.7, 0.92), K + Vector((0.3, 0.42, 0.46)), kcon)
box("k_back", (1.9, 0.10, 0.46), K + Vector((0.3, 0.02, 1.19)), kcon, rot=(math.radians(-14), 0, 0))
# radar screen texture: the path leaves the safe corridor
from PIL import Image, ImageDraw
im = Image.new("RGB", (640, 480), (4, 26, 14)); d_ = ImageDraw.Draw(im)
for x in range(0, 640, 40): d_.line([(x, 0), (x, 480)], fill=(14, 70, 36), width=1)
for y in range(0, 480, 40): d_.line([(0, y), (640, y)], fill=(14, 70, 36), width=1)
d_.line([(60, 440), (300, 60)], fill=(40, 150, 70), width=3); d_.line([(180, 440), (420, 60)], fill=(40, 150, 70), width=3)
pts = [(120, 440), (150, 380), (185, 320), (215, 270), (260, 225), (330, 200), (410, 190), (500, 170), (580, 120)]
d_.line(pts, fill=(120, 255, 140), width=7, joint="curve"); d_.ellipse([565, 105, 595, 135], fill=(255, 60, 40))
im.save(f"{OUT}/radar.png")
scr = plane("k_screen", (0.56, 0.40), K + Vector((0.05, 0.085, 1.19)), image_mat("radar", f"{OUT}/radar.png", 0.2, emit=2.6), rot=(math.radians(76), 0, math.pi))
for i in range(10):
    m_ = material(f"klamp{i}", "#101010", 0.3, emit=random.choice(["#ffb030", "#ff3a2a", "#62ff8a"]), emit_strength=5)
    box("klamp", (0.05, 0.012, 0.05), K + Vector((0.55 + (i % 5) * 0.1, 0.085 + (i // 5) * 0.03, 1.27 - (i // 5) * 0.14)), m_, rot=(math.radians(76), 0, 0))
SW = K + Vector((0.18, 0.5, 0.975))                 # destruct switch, by his right hand
box("sw_plate", (0.14, 0.1, 0.012), SW + Vector((0, 0, 0.004)), material("swp", "#e7c61f", 0.5))
swb = cyl("sw_button", 0.03, 0.03, SW + Vector((0, 0, 0.022)), material("swb", "#d81f1f", 0.3, emit="#ff2010", emit_strength=1.5))
for t_, z_ in ((c[14] - 0.25, 0.022), (c[14] - 0.12, 0.008)):
    swb.location = SW + Vector((0, 0, z_)); swb.keyframe_insert("location", frame=fr(t_))
bpy.ops.object.light_add(type="AREA", location=K + Vector((0.3, -1.2, 2.6))); kl = bpy.context.object; kl.data.energy = 420; kl.data.size = 2.5; kl.data.color = (0.75, 0.85, 1.0)
kc_ = kl.constraints.new("TRACK_TO"); kc_.target = empty("k_aim", K + Vector((0.3, 0.8, 1.3))); kc_.track_axis = "TRACK_NEGATIVE_Z"; kc_.up_axis = "UP_Y"
bpy.ops.object.light_add(type="AREA", location=K + Vector((0.1, 0.1, 1.45))); kg = bpy.context.object; kg.data.energy = 26; kg.data.size = 0.5; kg.data.color = (0.5, 1.0, 0.6)
kg.rotation_euler = (math.radians(-110), 0, 0); kg.location = K + Vector((0.1, 0.25, 1.25))
bpy.ops.object.light_add(type="AREA", location=K + Vector((1.8, 2.2, 2.2))); kr_ = bpy.context.object; kr_.data.energy = 160; kr_.data.size = 1.0; kr_.data.color = (1.0, 0.45, 0.3)
kc2 = kr_.constraints.new("TRACK_TO"); kc2.target = bpy.data.objects["k_aim"]; kc2.track_axis = "TRACK_NEGATIVE_Z"; kc2.up_axis = "UP_Y"
off = person("Business_Male_01", loc=K + Vector((0.3, 1.0, 0)), rot_z=0)
animate(off, "m_work_table", start=fr(c[12]) - 25, trim=(60, 260))
face_keys(off, "AK_04_BrowDownLeft", [(1, 0.7)]); face_keys(off, "AK_05_BrowDownRight", [(1, 0.7)])
blinks(off, [fr(t_) for t_ in (11.6, 12.9)])

# =====================================================================================
# CAMERA: one framing per caption chunk
# =====================================================================================
cam, aim, foc = camera(lens=32, fstop=4.0)
cam.data.clip_end = 20000
V = lambda *x: Vector(x)
head = V(0.22, 0.80, 1.62); Rp = V(R.x, R.y + 0.012, R.z + 0.02); desk = V(0.3, 0.5, 1.0)
ihead = V(-0.55, 0.60, 1.66); khead = K + V(0.22, 0.80, 1.62)
WIN = V(-3.0, 0.6, 1.6)
rp_ = lambda t: rocket(t)[0]
# (chunk, cam_a, aim_a, cam_b, aim_b, lens, fstop, focus or None, flight seconds into this framing)
F = [
 (0, V(-0.75, -0.25, 1.06), V(-0.12, 0.45, 1.20), V(-0.05, -0.80, 1.34), V(0.08, 0.55, 1.30), 31, 4.0, V(-0.1, 0.5, 1.2), 0),
 (1, V(0.95, -0.45, 2.0), V(0.27, 0.60, 1.10), V(0.22, -0.48, 1.70), V(0.24, 0.62, 1.12), 29, 4.0, None, .32),
 (2, Rp + V(0.12, -0.27, 0.28), Rp, Rp + V(-0.05, -0.15, 0.17), Rp, 50, 5.6, None, .32),
 (3, V(-0.22, 0.16, 1.40), head, V(0.34, 0.26, 1.46), head, 35, 2.8, None, .32),
 (4, V(-1.2, -0.5, 1.5), V(-3.0, 0.55, 1.7), V(-2.3, 0.2, 1.5), V(-3.2, 0.75, 1.75), 32, 5.6, V(RX, RY, 15), .32),
 (5, V(RX + 34, RY - 44, 5), V(RX, RY, 17), V(RX + 12, RY - 40, 9), V(RX, RY, 18), 30, 8, None, .38),
 (6, V(RX - 9, RY - 17, 2.5), V(RX, RY, 9), V(RX - 15, RY - 14, 4), V(RX, RY, 14), 24, 8, None, .30),
 (7, V(RX - 26, RY - 30, 8), V(RX, RY, 16), V(RX - 38, RY - 34, 14), rp_(T_SKY - 0.02) + V(0, 0, 8), 28, 8, None, .30),
 (8, V(-22, -52, -14), V(0, 0, 14), V(4, -44, -6), V(0, 0, 14), 30, 8, None, .12),
 (9, V(26, -30, 26), V(0, 0, 10), V(34, -18, 20), V(0, 0, 10), 32, 8, None, .30),
 (10, V(-6, -20, -24), V(0, 0, 16), V(-16, -22, -16), V(0, 0, 16), 24, 8, None, .30),
 (11, V(-40, -58, 6), V(0, 0, 12), V(-20, -70, 16), V(0, 0, 12), 34, 8, None, .30),
 (12, K + V(-0.5, -0.35, 1.50), K + V(0.22, 0.72, 1.52), K + V(0.45, -0.4, 1.56), K + V(0.22, 0.72, 1.52), 40, 2.8, None, .12),
 (13, K + V(0.95, 1.2, 1.72), K + V(0.05, 0.1, 1.2), K + V(0.55, 0.95, 1.38), SW + V(0, 0, 0.03), 30, 4.0, None, .30),
 (14, EXP + V(-30, -110, -30), EXP + V(6, 0, 6), EXP + V(10, -150, -20), EXP + V(10, 0, 8), 30, 8, None, .12),
 (15, V(1.45, -1.15, 1.75), V(-0.1, 0.6, 1.35), V(0.75, -1.45, 1.62), V(-0.12, 0.6, 1.38), 30, 4.5, None, .12),
 (16, V(-0.05, -0.30, 1.72), V(0.26, 0.56, 1.02), V(0.18, -0.05, 1.50), V(0.27, 0.56, 1.0), 32, 3.5, None, .30),
 (17, Rp + V(0.22, -0.20, 0.26), Rp + V(0.06, 0.05, 0), Rp + V(0.12, -0.22, 0.24), Rp + V(0.03, 0.05, 0), 45, 8, None, .30),
 (18, Rp + V(-0.02, -0.19, 0.16), Rp + V(0.0, 0.0, 0), Rp + V(0.05, -0.18, 0.155), Rp + V(0.06, 0.0, 0), 50, 8, None, .30),
 (19, V(0.75, 0.10, 1.34), head, V(0.48, -0.02, 1.46), head, 35, 2.8, None, .30),
 (20, Rp + V(0.11, -0.25, 0.27), Rp, Rp + V(0.0, -0.16, 0.18), Rp, 50, 8, None, .30),
 (21, Rp + V(-0.07, -0.13, 0.13), Rp, Rp + V(0.05, -0.10, 0.10), Rp, 55, 8, None, .26),
 (22, V(0.75, -1.3, 1.62), V(0.02, 0.62, 1.45), V(0.2, -1.45, 1.66), V(0.02, 0.62, 1.45), 30, 4.5, None, .26),
 (23, V(-0.02, -0.12, 1.52), ihead, V(-0.52, -0.22, 1.60), ihead, 38, 2.8, None, .30),
 (24, V(0.2, -0.2, 1.78), V(CX, CY, 1.2), V(0.75, 0.3, 1.7), V(CX, CY, 1.2), 26, 4.5, None, .32),
 (25, V(1.0, 0.9, 1.45), V(CX, 2.25, 1.2), V(2.0, 1.0, 1.25), V(CX, 2.25, 1.1), 28, 5.6, None, .28),
 (26, V(-24, -46, -18), V(0, 0, 12), V(6, -40, -4), V(0, 0, 12), 30, 8, None, .12),
 (27, V(26, -30, 22), V(0, 0, 8), V(8, -26, 30), V(4, 0, 8), 28, 8, None, .28),
 (28, V(-1.25, -1.05, 1.60), V(0.0, 0.62, 1.38), V(-0.45, -1.35, 1.70), V(0.0, 0.62, 1.40), 30, 4.5, None, .12),
 (29, V(0.9, -0.55, 1.22), V(*HY), V(0.25, -0.75, 1.28), V(*HY) + V(0, 0.2, 0.08), 30, 4.0, V(*HY), .30),
 (30, V(0.25, -0.75, 1.28), V(*HY) + V(0, 0.2, 0.08), V(-0.2, -0.42, 1.34), V(*HY) + V(0.0, 0.25, 0.1), 30, 4.0, V(*HY), 0),
]


def k3(o, v, f_):
    o.location = v; o.keyframe_insert("location", frame=f_)


FOLLOW = {8, 9, 10, 11, 26, 27}          # the camera rides with the rocket: offsets, not world points
F = [list(x) for x in F]
for i, x in enumerate(F):
    if x[0] in FOLLOW:
        t0 = c[x[0]]; tb = c[x[0] + 1] - (F[i + 1][8] if i + 1 < len(F) else 0)
        x.append((x[1], x[2], x[3], x[4], t0, tb))
        x[1], x[2], x[3], x[4] = rp_(t0) + x[1], rp_(t0 - 0.08) + x[2], rp_(tb) + x[3], rp_(tb - 0.08) + x[4]


for i, (ci, pa, aa, pb, ab, lens, fs, fo_, fl, *fol) in enumerate(F):
    t0, t1 = c[ci], c[ci + 1]
    nfl = F[i + 1][8] if i + 1 < len(F) else 0
    f0, f1 = fr(t0), fr(t1 - nfl)
    k3(cam, pa, f0); k3(aim, aa, f0); k3(cam, pb, f1); k3(aim, ab, f1)
    k3(foc, fo_ if fo_ is not None else aa, f0); k3(foc, fo_ if fo_ is not None else ab, f1)
    if fol:
        oa, aoa, ob, aob, ta, tb = fol[0]
        for f_ in range(f0 + 1, f1):
            t_ = (f_ - 1) / FPS; u = (t_ - ta) / max(tb - ta, 1e-3)
            k3(cam, rp_(t_) + oa.lerp(ob, u), f_); k3(aim, rp_(t_ - 0.08) + aoa.lerp(aob, u), f_)
    for f_ in (f0, f1):
        cam.data.lens = lens; cam.data.keyframe_insert("lens", frame=f_)
        cam.data.dof.aperture_fstop = fs; cam.data.dof.keyframe_insert("aperture_fstop", frame=f_)
    if i + 1 < len(F) and nfl >= 0.2:          # ease the flight: slow out, fast middle, slow in
        pn, an = F[i + 1][1], F[i + 1][2]; f2 = fr(t1)
        for u, g in ((0.3, 0.1), (0.7, 0.9)):
            ff = int(round(f1 + (f2 - f1) * u))
            if f1 < ff < f2:
                k3(cam, pb.lerp(pn, g), ff); k3(aim, ab.lerp(an, g), ff)

if a.chunks:
    a.still = [(c[i] + (c[i + 1] - F[i + 1][8] if i + 1 < len(F) else c[i + 1])) / 2 for i in range(len(F))]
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
