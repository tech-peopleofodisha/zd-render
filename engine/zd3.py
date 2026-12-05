"""zd3: real-3D engine for 3D story Shorts (free, CPU only).

People: Microsoft Rocketbox avatars (MIT, GitHub) with their own 417 mocap clips and 176 face shape keys.
Sets: blue rooms built from code (blue walls, pale tiled floor with dark grout, white skirting, daylight window).
Camera: continuous take; the camera flies between framings (about 0.45 s each) and keeps drifting/orbiting in between.

Get the assets (sparse, only what a shot needs):
  git clone --depth 1 --filter=blob:none --no-checkout https://github.com/microsoft/Microsoft-Rocketbox.git /tmp/rbx
  cd /tmp/rbx && git sparse-checkout init --no-cone && git sparse-checkout set '/Assets/Avatars/Professions/Business_Male_06/' \
     '/Assets/Animations/all_animations_max_motextr_static/m_work_table.max.fbx' && git checkout
"""
import bpy, math, os, glob
from mathutils import Vector, Euler

RBX = os.environ.get("RBX", "/tmp/rbx").rstrip("/") + "/Assets"


def hexrgb(h, lin=True):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    if lin:
        c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*c, 1.0)


# ---------------------------------------------------------------- scene
def reset(fps=30, res=(1080, 1920), samples=16):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = fps; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.engine = "CYCLES"; cy = sc.cycles
    cy.device = "CPU"; cy.samples = samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05
    cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"
    try:
        cy.denoising_prefilter = "ACCURATE"
    except Exception:
        pass
    cy.max_bounces = 5; cy.diffuse_bounces = 3; cy.glossy_bounces = 2; cy.transmission_bounces = 4; cy.transparent_max_bounces = 8
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    sc.render.film_transparent = False
    sc.render.use_persistent_data = True
    sc.view_settings.exposure = -0.6
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = hexrgb("#cfe3f5"); bg.inputs[1].default_value = 0.5
    return sc


def material(name, color="#ffffff", rough=0.5, metal=0.0, emit=None, emit_strength=1.0, alpha=1.0, sss=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexrgb(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = hexrgb(emit) if isinstance(emit, str) else emit
        b.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
    return m


def tex_node(m, path, noncolor=False):
    n = m.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    if noncolor:
        n.image.colorspace_settings.name = "Non-Color"
    return n


def assign(ob, m):
    ob.data.materials.clear(); ob.data.materials.append(m)


def box(name, size, loc, m, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new("bv", "BEVEL"); md.width = bevel; md.segments = 3
    assign(o, m)
    return o


def cyl(name, r, h, loc, m, verts=32, rot=(0, 0, 0), r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=verts)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object; o.name = name; assign(o, m)
    bpy.ops.object.shade_smooth()
    return o


def plane(name, size, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = (size[0], size[1], 1)
    bpy.ops.object.transform_apply(scale=True); assign(o, m)
    return o


def empty(name, loc):
    o = bpy.data.objects.new(name, None); o.location = loc; bpy.context.scene.collection.objects.link(o)
    return o


# ---------------------------------------------------------------- materials for sets
def tile_floor(name="floor", tile=0.30, light="#93bccf", dark="#86b0c6", grout="#2a4250"):
    """Pale blue square tiles with dark grout lines (the house floor). Brick texture with zero offset = a grid."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.22
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.0; br.squash = 1.0
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = tile; br.inputs["Row Height"].default_value = tile
    br.inputs["Mortar Size"].default_value = 0.004; br.inputs["Mortar Smooth"].default_value = 0.2
    br.inputs["Color1"].default_value = hexrgb(light); br.inputs["Color2"].default_value = hexrgb(dark)
    br.inputs["Mortar"].default_value = hexrgb(grout); br.inputs["Bias"].default_value = -0.6
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    # grout slightly rougher and recessed
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.25
    nt.links.new(br.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def wood(name="wood", base="#7a4a2b", dark="#4e2c17", scale=6.0, rough=0.45, axis="X"):
    """Grain streaks along the long axis plus faint growth rings."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.5, 40.0, 40.0) if axis == "X" else (40.0, 1.5, 40.0)
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 6
    nz.inputs["Distortion"].default_value = 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[0].color = hexrgb(dark)
    ramp.color_ramp.elements[1].position = 0.7; ramp.color_ramp.elements[1].color = hexrgb(base)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.05
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def painted_wall(name="wall", color="#3f8fca", rough=0.75):
    m = material(name, color, rough)
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 60; nz.inputs["Detail"].default_value = 8
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.03
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def image_mat(name, path, rough=0.6, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = rough
    t = tex_node(m, path); nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if emit:
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = emit
    return m


# ---------------------------------------------------------------- the blue room
def blue_room(w=6.0, d=6.0, h=3.0, wall="#3f8fca", window=True, origin=(0, 0, 0)):
    """Open towards -Y (camera side). Back wall at +Y, side walls at +-X."""
    ox, oy, oz = origin
    fl = plane("floor", (w, d), (ox, oy, oz), tile_floor())
    wm = painted_wall("wall", wall)
    back = box("wall_back", (w, 0.1, h), (ox, oy + d / 2, oz + h / 2), wm)
    left = box("wall_left", (0.1, d, h), (ox - w / 2, oy, oz + h / 2), wm)
    right = box("wall_right", (0.1, d, h), (ox + w / 2, oy, oz + h / 2), wm)
    sk = material("skirting", "#eef3f6", 0.4)
    box("skirt_back", (w, 0.03, 0.12), (ox, oy + d / 2 - 0.065, oz + 0.06), sk)
    box("skirt_left", (0.03, d, 0.12), (ox - w / 2 + 0.065, oy, oz + 0.06), sk)
    box("skirt_right", (0.03, d, 0.12), (ox + w / 2 - 0.065, oy, oz + 0.06), sk)
    ceil = box("ceiling", (w, d, 0.1), (ox, oy, oz + h + 0.05), material("ceil", "#f2f6f8", 0.8))
    if window:
        # window in the left wall: a hole made with a boolean, wooden frame, bright sky behind
        cut = box("win_cut", (0.4, 1.4, 1.3), (ox - w / 2, oy + 0.6, oz + 1.55), material("cut"))
        md = left.modifiers.new("win", "BOOLEAN"); md.object = cut; md.operation = "DIFFERENCE"
        cut.hide_render = True; cut.display_type = "WIRE"
        fr = wood("frame", "#6a3f22", "#4a2a15", 3)
        for dz in (-0.65, 0.65):
            box("win_fr_h", (0.14, 1.5, 0.08), (ox - w / 2, oy + 0.6, oz + 1.55 + dz), fr)
        for dy in (-0.7, 0.7, 0.0):
            box("win_fr_v", (0.14, 0.08 if dy else 0.05, 1.38), (ox - w / 2, oy + 0.6 + dy, oz + 1.55), fr)
        box("win_fr_mid", (0.14, 1.4, 0.05), (ox - w / 2, oy + 0.6, oz + 1.55), fr)
        sky = material("sky", "#bfe0ff", 1.0, emit="#cfe8ff", emit_strength=3.0)
        plane("sky", (3.5, 3.0), (ox - w / 2 - 1.2, oy + 0.6, oz + 1.6), sky, rot=(math.pi / 2, 0, math.pi / 2))
        bpy.ops.object.light_add(type="AREA", location=(ox - w / 2 - 0.3, oy + 0.6, oz + 1.6), rotation=(0, -math.pi / 2, 0))
        L = bpy.context.object; L.name = "win_light"; L.data.shape = "RECTANGLE"; L.data.size = 1.4; L.data.size_y = 1.3
        L.data.energy = 700; L.data.color = hexrgb("#e6f2ff", False)[:3]
    return dict(floor=fl, back=back, left=left, right=right, ceiling=ceil)


def studio_lights(target=(0, 0, 1.2), key=900, fill=300, rim=500):
    tx, ty, tz = target
    out = []
    for name, loc, e, size, col in (("key", (tx - 1.8, ty - 2.6, tz + 1.6), key, 2.2, "#fff6ea"),
                                    ("fill", (tx + 2.4, ty - 2.0, tz + 0.6), fill, 3.0, "#e8f1ff"),
                                    ("rim", (tx + 1.2, ty + 2.2, tz + 1.4), rim, 1.5, "#ffffff")):
        bpy.ops.object.light_add(type="AREA", location=loc)
        L = bpy.context.object; L.name = name; L.data.energy = e; L.data.size = size; L.data.color = hexrgb(col, False)[:3]
        c = L.constraints.new("TRACK_TO"); c.target = empty(name + "_aim", target); c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
        out.append(L)
    return out


# ---------------------------------------------------------------- people
def _relink(mats, texdir):
    for m in mats:
        if not m or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                p = os.path.join(texdir, os.path.basename(n.image.filepath.replace("\\", "/")))
                if os.path.exists(p):
                    n.image.filepath = p; n.image.reload()


def _rebuild(m, texdir, skin=False):
    """Clean Principled material from the Rocketbox textures: colour, normal, specular->roughness."""
    base = m.name.split(".")[0]
    files = {k: os.path.join(texdir, f"{base}_{k}.tga") for k in ("color", "normal", "specular", "opacity")}
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs[0])
    if os.path.exists(files["color"]):
        t = tex_node(m, files["color"]); nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        if os.path.exists(files["opacity"]):
            o = tex_node(m, files["opacity"], True); nt.links.new(o.outputs["Color"], b.inputs["Alpha"])
        elif t.image.channels == 4 and ("hair" in base or "opacity" in base):
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    if os.path.exists(files["normal"]):
        t = tex_node(m, files["normal"], True); nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.8
        nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if os.path.exists(files["specular"]):
        t = tex_node(m, files["specular"], True); mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 0.75; mr.inputs["To Max"].default_value = 0.32
        nt.links.new(t.outputs["Color"], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = 0.55
    if skin:
        b.inputs["Subsurface Weight"].default_value = 0.12
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2); b.inputs["Subsurface Scale"].default_value = 0.012


def person(avatar, loc=(0, 0, 0), rot_z=0.0, facial=True):
    hits = glob.glob(f"{RBX}/Avatars/*/{avatar}/Export/{avatar}{'_facial' if facial else ''}.fbx")
    assert hits, f"avatar {avatar} not checked out"
    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.fbx(filepath=hits[0], automatic_bone_orientation=False)
    new = [bpy.data.objects[k] for k in set(bpy.data.objects.keys()) - before]
    arm = next(o for o in new if o.type == "ARMATURE")
    meshes = [o for o in new if o.type == "MESH"]
    texdir = os.path.join(os.path.dirname(os.path.dirname(hits[0])), "Textures")
    mats = {m for o in meshes for m in o.data.materials if m}
    _relink(mats, texdir)
    for m in mats:
        _rebuild(m, texdir, skin=("head" in m.name or "body" in m.name))
    for o in meshes:
        for p in o.data.polygons:
            p.use_smooth = True
    # clips animate the armature object itself, so place the person with a parent empty
    root = empty(avatar + "_root", loc); root.rotation_euler = (0, 0, rot_z)
    arm.parent = root
    arm.name = avatar
    face = next((o for o in meshes if o.data.shape_keys), None)
    return dict(arm=arm, meshes=meshes, face=face, root=root)


def animate(p, clip, start=1, speed=1.0, blend=8, folder="all_animations_max_motextr_static", trim=None, hold=True):
    """Play a Rocketbox clip on the person, starting at frame `start` (clips are 30 fps).

    Each clip file carries its own skeleton, and its rest pose is not always the avatar's (arms down vs arms out),
    so copying the action across leaves the arms spread on many clips. Instead the clip's own skeleton plays the
    action and every avatar bone copies its world rotation (and the hips' position). A later clip takes over from
    its start frame, blended over `blend` frames."""
    path = f"{RBX}/Animations/{folder}/{clip}.max.fbx"
    assert os.path.exists(path), f"clip {clip} not checked out"
    before_o = set(bpy.data.objects.keys())
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False)
    new_o = [bpy.data.objects[k] for k in set(bpy.data.objects.keys()) - before_o]
    src = next(o for o in new_o if o.type == "ARMATURE")
    for o in new_o:
        if o is not src:
            bpy.data.objects.remove(o, do_unlink=True)
    act = src.animation_data.action; act.name = clip
    src.animation_data.action = None
    tr = src.animation_data.nla_tracks.new(); st = tr.strips.new(clip, int(start), act)
    try:
        st.action_slot = act.slots[0]
    except Exception:
        pass
    if trim:
        st.action_frame_start, st.action_frame_end = trim
    st.scale = 1.0 / speed
    st.extrapolation = "HOLD" if hold else "NOTHING"
    src.name = f"{p['arm'].name}_{clip}_{int(start)}"
    src.parent = p["root"]
    arm = p["arm"]; first = not p.get("clips"); cons = []
    for pb in arm.pose.bones:
        if pb.name not in src.pose.bones:
            continue
        kinds = ["COPY_ROTATION"] + (["COPY_LOCATION"] if pb.name in ("Bip01", "Bip01 Pelvis") else [])
        for kind in kinds:
            c_ = pb.constraints.new(kind); c_.target = src; c_.subtarget = pb.name
            c_.target_space = "WORLD"; c_.owner_space = "WORLD"
            if not first:
                c_.influence = 0.0; c_.keyframe_insert("influence", frame=int(start) - blend)
                c_.influence = 1.0; c_.keyframe_insert("influence", frame=int(start))
            cons.append(c_)
    p.setdefault("clips", []).append((clip, int(start), src))
    return st

def _fcurves(act):
    try:
        return list(act.layers[0].strips[0].channelbag(act.slots[0]).fcurves)
    except Exception:
        return list(getattr(act, "fcurves", []))


def base_pose(p, clip="m_idle_look_around_01", frame=40, folder="all_animations_max_motextr_static"):
    """Some clips only key the bones that move; the rest would sit in the arms-out bind pose.
    Copy a relaxed standing pose onto every bone first, so unkeyed bones hang naturally."""
    path = f"{RBX}/Animations/{folder}/{clip}.max.fbx"
    before_o = set(bpy.data.objects.keys()); before_a = set(bpy.data.actions.keys())
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False)
    new_o = [bpy.data.objects[k] for k in set(bpy.data.objects.keys()) - before_o]
    src = next(o for o in new_o if o.type == "ARMATURE"); act = src.animation_data.action
    arm = p["arm"]
    for fc in _fcurves(act):
        if not fc.data_path.startswith("pose.bones"):
            continue
        bone = fc.data_path.split('"')[1]; prop = fc.data_path.rsplit(".", 1)[1]
        pb = arm.pose.bones.get(bone)
        if pb is None:
            continue
        if prop == "rotation_quaternion":
            pb.rotation_mode = "QUATERNION"
        getattr(pb, prop)[fc.array_index] = fc.evaluate(frame)
    for o in new_o:
        bpy.data.objects.remove(o, do_unlink=True)
    for k in set(bpy.data.actions.keys()) - before_a:
        bpy.data.actions.remove(bpy.data.actions[k])


def arms_down(p, deg=58):
    """Rocketbox gesture clips often leave the upper arms unkeyed, so they stay in the arms-out bind pose.
    Rotate both upper arms down once (unkeyed pose values persist; clips that do key the arms override them).
    Call right after person(), before animate()."""
    from mathutils import Quaternion
    arm = p["arm"]
    for side in ("L", "R"):
        pb = arm.pose.bones[f"Bip01 {side} UpperArm"]; hand = arm.pose.bones[f"Bip01 {side} Hand"]
        pb.rotation_mode = "QUATERNION"; best = None
        for ax in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            pb.rotation_quaternion = Quaternion(ax, math.radians(deg))
            bpy.context.view_layer.update()
            z = (arm.matrix_world @ hand.head).z
            if best is None or z < best[0]:
                best = (z, ax)
        pb.rotation_quaternion = Quaternion(best[1], math.radians(deg))
    bpy.context.view_layer.update()


def face_keys(p, key, keys):
    """keys: [(frame, value), ...] on one shape key."""
    sk = p["face"].data.shape_keys.key_blocks.get(key)
    if sk is None:
        return
    for f, v in keys:
        sk.value = v; sk.keyframe_insert("value", frame=f)


def blinks(p, frames, dur=5):
    for f in frames:
        for k in ("AK_09_EyeBlinkLeft", "AK_10_EyeBlinkRight"):
            face_keys(p, k, [(f - 1, 0), (f + dur // 2, 1), (f + dur, 0)])


# ---------------------------------------------------------------- camera
def camera(lens=32, fstop=2.8):
    cd = bpy.data.cameras.new("cam"); cd.lens = lens; cd.sensor_fit = "VERTICAL"; cd.sensor_height = 24
    cam = bpy.data.objects.new("cam", cd); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera = cam
    aim = empty("aim", (0, 0, 1)); foc = empty("focus", (0, 0, 1))
    c = cam.constraints.new("TRACK_TO"); c.target = aim; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    cd.dof.use_dof = True; cd.dof.focus_object = foc; cd.dof.aperture_fstop = fstop
    return cam, aim, foc


def orbit_pos(center, radius, az_deg, height):
    a = math.radians(az_deg)
    return (center[0] + radius * math.sin(a), center[1] - radius * math.cos(a), height)


def choreograph(cam, aim, foc, framings, fps=30, flight=0.45):
    """framings: list of dict(t0, t1, a=(pos_start, aim_start), b=(pos_end, aim_end), focus=xyz, lens=mm).
    The camera holds each framing from t0 to t1 - flight while drifting from a to b, then flies to the next framing."""
    def kf(o, loc, f):
        o.location = loc; o.keyframe_insert("location", frame=f)
    for i, fr in enumerate(framings):
        f0 = int(round(fr["t0"] * fps)) + 1
        last = i == len(framings) - 1
        f_end = int(round((fr["t1"] - (0 if last else flight)) * fps)) + 1
        (p0, a0), (p1, a1) = fr["a"], fr["b"]
        # mid key bends the path into an arc (orbit feel)
        pm = tuple((p0[k] + p1[k]) / 2 for k in range(3))
        if fr.get("arc"):
            cx, cy = a0[0], a0[1]
            ang = math.atan2(pm[1] - cy, pm[0] - cx); r = math.dist(p0[:2], (cx, cy))
            pm = (cx + r * math.cos(ang), cy + r * math.sin(ang), pm[2])
        am = tuple((a0[k] + a1[k]) / 2 for k in range(3))
        kf(cam, p0, f0); kf(aim, a0, f0)
        kf(cam, pm, (f0 + f_end) // 2); kf(aim, am, (f0 + f_end) // 2)
        kf(cam, p1, f_end); kf(aim, a1, f_end)
        kf(foc, fr.get("focus", a0), f0); kf(foc, fr.get("focus_end", fr.get("focus", a1)), f_end)
        if "lens" in fr:
            cam.data.lens = fr["lens"]; cam.data.keyframe_insert("lens", frame=f0)
            cam.data.lens = fr.get("lens_end", fr["lens"]); cam.data.keyframe_insert("lens", frame=f_end)
    return cam
