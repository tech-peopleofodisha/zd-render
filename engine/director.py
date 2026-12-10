"""director.py: a camera that never stops, tuned to measured numbers.

Two measured references move the camera in about 95% of frames, at a median of about 0.15 frame heights a
second, and fly to each new framing in about 0.5 s. Here every framing drifts for its whole length at a speed
set in frame heights a second (so a close-up drifts a few centimetres and a wide shot a metre or more), and the
flight to the next framing is a cubic curve that keeps the camera's speed, so it never parks. Scene changes can
be a whip pan: the camera swings away fast at the end of one scene and swings in at the start of the next.

Shot fields (one dict per framing):
  t0, t1      seconds (caption chunk times)
  target      (x, y, z) the point framed (a face, a hand, a button)
  dist, az, el  camera distance (m), azimuth (deg, 0 = camera at -Y looking +Y), elevation (deg)
  lens        focal length (mm, 24 mm vertical sensor)
  move        "orbit" | "truck" | "push" | "pull" | "crane" | "rise" (default "orbit")
  dir         +1 / -1 (direction of the move)
  speed       frame heights a second (default SPEED)
  whip        True: arrive with a whip pan (use on the first framing of a new scene)
  fstop       aperture (default 5.6)
  bounds      ((x0, y0, z0), (x1, y1, z1)): clamp the camera inside this box (rooms, elevator cars)
"""
import math
from mathutils import Vector

SPEED = 0.15          # frame heights per second
FLIGHT = 0.5          # seconds for a flight between framings in one scene
WHIP = 5              # frames each side of a whip cut
WHIP_DEG = 55.0


def _cam_pos(target, dist, az, el):
    a, e = math.radians(az), math.radians(el)
    t = Vector(target)
    return t + Vector((dist * math.cos(e) * math.sin(a), -dist * math.cos(e) * math.cos(a), dist * math.sin(e)))


def _inside(p, b, m=0.0):
    return all(b[0][k] + m <= p[k] <= b[1][k] - m for k in range(3))


def _shot_fn(s):
    """Position, aim and lens of one framing as functions of time (extrapolate past its ends).

    With bounds, a camera that would start outside the box moves in along its line to the target, and a move
    that would run into a wall is swapped for one that stays inside (reverse, push, pull, crane), because a
    clamped camera parks against the wall and the picture stops moving."""
    b = s.get("bounds")
    if not b:
        return _shot_fn_raw(s)
    s = dict(s); m = 0.02
    while not _inside(_cam_pos(s["target"], s.get("dist", 2.0), s.get("az", 0.0), s.get("el", 5.0)), b, m) and s.get("dist", 2.0) > 0.18:
        s["dist"] = s.get("dist", 2.0) * 0.93
    t0, t1 = s["t0"], s["t1"]
    ts = [t0 + (t1 - t0) * k / 10 for k in range(11)] + [t0 - 0.3, t1 + 0.3]
    best, best_n = None, -1
    mv, d = s.get("move", "orbit"), s.get("dir", 1)
    for cand in ((mv, d), (mv, -d), ("push", d), ("push", -d), ("pull", d), ("rise", 1), ("crane", 1)):
        c_ = dict(s, move=cand[0], dir=cand[1]); fn = _shot_fn_raw(c_)
        n = sum(_inside(fn(t)[0], b) for t in ts)
        if n > best_n:
            best, best_n = fn, n
        if n == len(ts):
            break
    return best


def _shot_fn_raw(s):
    t0, t1 = s["t0"], s["t1"]
    tgt = Vector(s["target"]); dist = s.get("dist", 2.0); az = s.get("az", 0.0); el = s.get("el", 5.0)
    lens = s.get("lens", 35.0); move = s.get("move", "orbit"); d = s.get("dir", 1)
    spd = s.get("speed", SPEED)
    H = dist * 24.0 / lens                      # visible frame height at the target, metres
    v = spd * H                                 # metres a second of apparent motion at the target
    p0 = _cam_pos(tgt, dist, az, el)
    fwd = (tgt - p0).normalized(); right = fwd.cross(Vector((0, 0, 1))).normalized()

    def at(t):
        u = t - t0
        if move == "orbit":
            a = az + d * math.degrees(v * u / max(dist, 0.05))
            return _cam_pos(tgt, dist, a, el), tgt.copy(), lens
        if move == "truck":
            off = right * (d * v * u)
            return p0 + off, tgt + off, lens
        if move in ("push", "pull"):
            k = -1 if move == "push" else 1
            dd = max(0.15, dist + k * 0.6 * v * u)
            a = az + d * math.degrees(0.4 * v * u / max(dist, 0.05))
            return _cam_pos(tgt, dd, a, el), tgt.copy(), lens
        if move in ("crane", "rise"):
            k = 1 if move == "rise" else -1
            off = Vector((0, 0, k * v * u))
            return p0 + off, tgt + off * 0.5, lens
        return p0, tgt.copy(), lens
    return at


def _hermite(p0, m0, p1, m1, x):
    x2, x3 = x * x, x * x * x
    return (2 * x3 - 3 * x2 + 1) * p0 + (x3 - 2 * x2 + x) * m0 + (-2 * x3 + 3 * x2) * p1 + (x3 - x2) * m1


def _rot_about(cam, aim, deg):
    """Aim point swung `deg` degrees around the camera's vertical axis."""
    v = aim - cam
    a = math.radians(deg)
    return cam + Vector((v.x * math.cos(a) - v.y * math.sin(a), v.x * math.sin(a) + v.y * math.cos(a), v.z))


def frames(shots, fps=30, nframes=None):
    """Per-frame (camera position, aim, lens, focus point, fstop) for the whole video."""
    fns = [_shot_fn(s) for s in shots]
    nframes = nframes or int(round(shots[-1]["t1"] * fps)) + 1
    out = []
    for f in range(1, nframes + 1):
        t = (f - 1) / fps
        i = max(k for k, s in enumerate(shots) if s["t0"] <= t + 1e-9) if t >= shots[0]["t0"] else 0
        s = shots[i]
        pos, aim, lens = fns[i](t)
        # flight into this framing (from the previous one) or out of it (to the next), centred on the boundary
        h = FLIGHT / 2
        for j, side in ((i, "in"), (i + 1, "out")):
            if j <= 0 or j >= len(shots):
                continue
            tb = shots[j]["t0"]
            if shots[j].get("whip"):
                w = WHIP / fps
                if tb - w <= t < tb:            # swing away at the end of the old scene
                    x = (t - (tb - w)) / w
                    p, a_, l_ = fns[j - 1](t)
                    pos, aim, lens = p, _rot_about(p, a_, WHIP_DEG * x * x), l_
                elif tb <= t < tb + w:          # swing in at the start of the new one
                    x = (t - tb) / w
                    p, a_, l_ = fns[j](t)
                    pos, aim, lens = p, _rot_about(p, a_, -WHIP_DEG * (1 - x) ** 2), l_
                continue
            if tb - h <= t < tb + h:
                ta, tb2 = tb - h, tb + h
                dt = 1.0 / fps
                pa, aa, la = fns[j - 1](ta); pa2, aa2, _ = fns[j - 1](ta + dt)
                pb, ab, lb = fns[j](tb2); pb0, ab0, _ = fns[j](tb2 - dt)
                span = tb2 - ta
                mpa = (pa2 - pa) / dt * span; mpb = (pb - pb0) / dt * span
                maa = (aa2 - aa) / dt * span; mab = (ab - ab0) / dt * span
                x = (t - ta) / span
                pos = _hermite(pa, mpa, pb, mpb, x); aim = _hermite(aa, maa, ab, mab, x)
                lens = la + (lb - la) * (3 * x * x - 2 * x * x * x)
                s = shots[j] if x > 0.5 else shots[j - 1]
        b = s.get("bounds")
        if b:                                   # keep the camera inside a room (an elevator car)
            pos = Vector([min(max(pos[k], b[0][k]), b[1][k]) for k in range(3)])
        out.append((pos, aim, lens, Vector(s["target"]), s.get("fstop", 5.6)))
    return out


def apply(cam, aim_obj, focus_obj, shots, fps=30, nframes=None):
    """Key the camera, its aim empty and its focus empty on every frame (linear between frames)."""
    fr = frames(shots, fps, nframes)
    for f, (pos, aim, lens, foc, fstop) in enumerate(fr, start=1):
        cam.location = pos; cam.keyframe_insert("location", frame=f)
        aim_obj.location = aim; aim_obj.keyframe_insert("location", frame=f)
        focus_obj.location = foc; focus_obj.keyframe_insert("location", frame=f)
        cam.data.lens = lens; cam.data.keyframe_insert("lens", frame=f)
        cam.data.dof.aperture_fstop = fstop; cam.data.dof.keyframe_insert("aperture_fstop", frame=f)
    return fr
