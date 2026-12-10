"""cmu.py: play CMU motion-capture clips (BVH) on Rocketbox avatars.

The CMU Graphics Lab motion capture database (2,548 clips, mirrored at github.com/sfd158/cmu-mocap) has no
use restrictions. Its skeleton is not the avatar's, so each clip is retargeted:

- frame 1 of every CMU BVH file is a T-pose; the avatar's rest is an A-pose. Each avatar bone is first swung
  so it points the way the CMU bone points in that T-pose;
- every later frame applies the CMU bone's world rotation change since frame 1 (turned to the avatar's facing);
- the hips' movement since frame 1 is scaled by the leg-length ratio.

The result is baked onto a hidden copy of the avatar's own armature (same rest pose), and the avatar copies its
world rotations exactly like a Rocketbox clip in zd3.animate(), so CMU and Rocketbox clips blend into each other.
"""
import os
import bpy
import addon_utils
from mathutils import Matrix, Vector, Quaternion
import zd3

CMU = os.environ.get("CMU", "/tmp/cmu").rstrip("/") + "/data"
SRC_FPS = 120

# avatar bone: (CMU joint, avatar direction joints, CMU direction joints)
MAP = {
    "Bip01 Pelvis": ("Hips", None, None),
    # spine, neck and clavicles keep the avatar's own rest shape (CMU's clavicles point up and out, which would
    # hunch the shoulders); only their rotation change since frame 1 is applied
    "Bip01 Spine": ("LowerBack", None, None),
    "Bip01 Spine1": ("Spine", None, None),
    "Bip01 Spine2": ("Spine1", None, None),
    "Bip01 Neck": ("Neck", None, None),
    "Bip01 Head": ("Head", None, None),
}
for s, S in (("L", "Left"), ("R", "Right")):
    MAP.update({
        f"Bip01 {s} Clavicle": (f"{S}Shoulder", None, None),
        f"Bip01 {s} UpperArm": (f"{S}Arm", (f"Bip01 {s} UpperArm", f"Bip01 {s} Forearm"), (f"{S}Arm", f"{S}ForeArm")),
        f"Bip01 {s} Forearm": (f"{S}ForeArm", (f"Bip01 {s} Forearm", f"Bip01 {s} Hand"), (f"{S}ForeArm", f"{S}Hand")),
        f"Bip01 {s} Hand": (f"{S}Hand", (f"Bip01 {s} Hand", f"Bip01 {s} Finger2"), (f"{S}ForeArm", f"{S}Hand")),
        f"Bip01 {s} Thigh": (f"{S}UpLeg", (f"Bip01 {s} Thigh", f"Bip01 {s} Calf"), (f"{S}UpLeg", f"{S}Leg")),
        f"Bip01 {s} Calf": (f"{S}Leg", (f"Bip01 {s} Calf", f"Bip01 {s} Foot"), (f"{S}Leg", f"{S}Foot")),
        f"Bip01 {s} Foot": (f"{S}Foot", (f"Bip01 {s} Foot", f"Bip01 {s} Toe0"), (f"{S}Foot", f"{S}ToeBase")),
    })


def _depth_order(bones):
    return sorted(bones, key=lambda b: len(b.parent_recursive))


def _import_bvh(clip):
    path = clip if os.path.isabs(clip) else f"{CMU}/{int(clip.split('_')[0]):03d}/{clip}.bvh"
    assert os.path.exists(path), f"CMU clip {clip} not checked out ({path})"
    addon_utils.enable("io_anim_bvh", default_set=True)
    before = set(bpy.data.objects.keys())
    bpy.ops.import_anim.bvh(filepath=path, rotate_mode="QUATERNION", use_fps_scale=False,
                            update_scene_fps=False, update_scene_duration=False, axis_forward="-Z", axis_up="Y")
    src = next(bpy.data.objects[k] for k in set(bpy.data.objects.keys()) - before)
    tracks = {}
    for fc in zd3._fcurves(src.animation_data.action):
        name = fc.data_path.split('"')[1]
        prop = fc.data_path.rsplit(".", 1)[1]
        tracks.setdefault(name, {}).setdefault(prop, {})[fc.array_index] = fc
    nframes = int(max(fc.range()[1] for t in tracks.values() for p in t.values() for fc in p.values()))
    return src, tracks, nframes


def _eval(src, tracks, frame, order):
    """Armature-space pose matrices of the BVH skeleton at a (fractional) source frame, from the fcurves."""
    out = {}
    for b in order:
        t = tracks.get(b.name, {})
        q = t.get("rotation_quaternion")
        q = Quaternion([q[i].evaluate(frame) if q and i in q else (1.0 if i == 0 else 0.0) for i in range(4)])
        lo = t.get("location")
        lo = Vector([lo[i].evaluate(frame) if lo and i in lo else 0.0 for i in range(3)])
        basis = Matrix.Translation(lo) @ q.normalized().to_matrix().to_4x4()
        if b.parent:
            out[b.name] = out[b.parent.name] @ (b.parent.matrix_local.inverted() @ b.matrix_local) @ basis
        else:
            out[b.name] = b.matrix_local @ basis
    return out


def animate_cmu(p, clip, start, frames=None, trim=0.0, speed=1.0, blend=8, root_motion=True, turn=0.0, origin=None):
    """Play CMU clip `clip` (e.g. "111_12") on person `p` from frame `start` for `frames` frames (30 fps).
    trim: seconds skipped at the start of the clip (frame 1 is the T-pose, so trim at least 0.1).
    turn: extra yaw in degrees applied to the motion.
    origin: world (x, y) where the hips start; "auto" = where the avatar's hips are just before `start`
    (so a clip can pick up where a walking clip left the person). Returns the hidden driver armature."""
    src, tracks, nsrc = _import_bvh(clip)
    order_s = _depth_order(src.data.bones)
    arm = p["arm"]
    drv = arm.copy(); drv.data = arm.data.copy(); drv.animation_data_clear()
    for pb in drv.pose.bones:
        for c_ in list(pb.constraints):
            pb.constraints.remove(c_)
    bpy.context.scene.collection.objects.link(drv)
    drv.name = f"{arm.name}_cmu_{clip}_{int(start)}"
    drv.hide_render = True; drv.hide_viewport = True
    bpy.context.view_layer.update()
    W = drv.matrix_world.copy(); RW = W.to_3x3().normalized(); RWi = RW.inverted()
    tb = {b.name: b for b in drv.data.bones}
    order_t = _depth_order(drv.data.bones)

    # reference: CMU frame 1 (T-pose) and the avatar rest pose, both in world space
    F1 = _eval(src, tracks, 1.0, order_s)
    ps = {k: m.translation.copy() for k, m in F1.items()}
    pt = {k: W @ b.head_local for k, b in tb.items()}
    up = Vector((0, 0, 1))
    # facing: where the actor faces on the first frame played (actors often turn away from their T-pose facing)
    Pst = _eval(src, tracks, min(nsrc, 1.0 + trim * SRC_FPS), order_s)
    fwd_s = (Pst["LeftUpLeg"].translation - Pst["RightUpLeg"].translation).cross(up); fwd_s.z = 0; fwd_s.normalize()
    fwd_t = (pt["Bip01 L Thigh"] - pt["Bip01 R Thigh"]).cross(up); fwd_t.z = 0; fwd_t.normalize()
    G = fwd_s.rotation_difference(fwd_t).to_matrix() @ Quaternion(up, __import__("math").radians(turn)).to_matrix()
    Gi = G.inverted()
    rot1 = {k: m.to_3x3().normalized() for k, m in F1.items()}
    RtT = {}
    for name, (sj, td, sd) in MAP.items():
        Rrest = RW @ tb[name].matrix_local.to_3x3().normalized()
        if td:
            dt = pt[td[1]] - pt[td[0]]; ds = G @ (ps[sd[1]] - ps[sd[0]])
            Rrest = dt.rotation_difference(ds).to_matrix() @ Rrest
        RtT[name] = Rrest
    toe_t = min(pt["Bip01 L Toe0"].z, pt["Bip01 R Toe0"].z)
    toe_s = min(ps["LeftToeBase"].z, ps["RightToeBase"].z)
    # frame 1's T-pose keeps the hips where frame 2 has them, so leg length comes from frame 1's own shape
    scale = (pt["Bip01 Pelvis"].z - toe_t) / max(1e-6, ps["Hips"].z - toe_s)
    # the floor: lowest toe over the clip (frame 1 excluded)
    floor_s = min(min(P_["LeftToeBase"].translation.z, P_["RightToeBase"].translation.z)
                  for P_ in (_eval(src, tracks, f, order_s) for f in range(2, nsrc + 1, 12)))
    P0 = _eval(src, tracks, min(nsrc, 1.0 + trim * SRC_FPS), order_s)["Hips"].translation.copy()
    hips_rest_t = pt["Bip01 Pelvis"].copy()
    if origin == "auto":
        sc = bpy.context.scene; keep = sc.frame_current
        sc.frame_set(max(1, int(start) - blend)); bpy.context.view_layer.update()
        hp = arm.matrix_world @ arm.pose.bones["Bip01 Pelvis"].head
        sc.frame_set(keep)
        origin = (hp.x, hp.y)
    if origin is not None:
        hips_rest_t.x, hips_rest_t.y = origin

    if frames is None:
        frames = int(((nsrc - 1) / SRC_FPS - trim) * 30 / speed)
    prevq = {}
    for i in range(frames + 1):
        f_t = int(start) + i
        f_s = min(nsrc, 1.0 + (trim + i * speed / 30.0) * SRC_FPS)
        P = _eval(src, tracks, f_s, order_s)
        Ra = {}
        for name, (sj, td, sd) in MAP.items():
            delta = P[sj].to_3x3().normalized() @ rot1[sj].inverted()
            Ra[name] = RWi @ (G @ delta @ Gi @ RtT[name])
        h = P["Hips"].translation
        dh = Vector((h.x - P0.x, h.y - P0.y, 0.0)) * scale
        if not root_motion:
            dh.x = dh.y = 0.0
        hw = hips_rest_t + G @ dh
        hw.z = toe_t + (h.z - floor_s) * scale
        hip_a = W.inverted() @ hw
        Mt = {}
        for b in order_t:
            L = (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else b.matrix_local
            Mp = Mt[b.parent.name] if b.parent else Matrix.Identity(4)
            base = Mp @ L
            if b.name not in Ra:
                Mt[b.name] = base
                continue
            pos = hip_a if b.name == "Bip01 Pelvis" else base.translation
            basis = L.inverted() @ Mp.inverted() @ (Matrix.Translation(pos) @ Ra[b.name].to_4x4())
            q = basis.to_quaternion().normalized()
            if b.name in prevq and prevq[b.name].dot(q) < 0:
                q = -q
            prevq[b.name] = q
            loc = basis.translation if b.name == "Bip01 Pelvis" else Vector()
            Mt[b.name] = base @ (Matrix.Translation(loc) @ q.to_matrix().to_4x4())
            pb = drv.pose.bones[b.name]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f_t)
            if b.name == "Bip01 Pelvis":
                pb.location = loc
                pb.keyframe_insert("location", frame=f_t)
    bpy.data.objects.remove(src, do_unlink=True)

    # every bone follows the driver (face and finger bones stay at rest under the moving head and hands;
    # leaving them on an earlier clip would twist them against the new head and hand angles)
    first = not p.get("clips")
    for name in [b.name for b in drv.data.bones]:
        pb = arm.pose.bones[name]
        for kind in ["COPY_ROTATION"] + (["COPY_LOCATION"] if name == "Bip01 Pelvis" else []):
            c_ = pb.constraints.new(kind); c_.target = drv; c_.subtarget = name
            c_.target_space = "WORLD"; c_.owner_space = "WORLD"
            if not first:
                c_.influence = 0.0; c_.keyframe_insert("influence", frame=int(start) - blend)
                c_.influence = 1.0; c_.keyframe_insert("influence", frame=int(start))
    p.setdefault("clips", []).append((f"cmu_{clip}", int(start), drv))
    return drv
