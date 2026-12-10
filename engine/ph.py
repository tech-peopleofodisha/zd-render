"""ph.py: Poly Haven models, textures and HDRIs (all CC0). Powered by Poly Haven: https://polyhaven.com

Files come from the public API into a cache folder (PH_CACHE). The render runners can reach the API; where it
can't be reached (an offline workspace), every call falls back to a stand-in (a box of the right size, a plain
material, the existing sky), so scenes still build and preview everywhere.

`python3 ph.py prefetch videos/<name>/assets.txt` downloads every `ph:` line ahead of time (no Blender needed):
  ph:model:<id>[:<res>]   ph:texture:<id>[:<res>]   ph:hdri:<id>[:<res>]
"""
import json
import os
import sys
import urllib.request

API = "https://api.polyhaven.com"
UA = {"User-Agent": "zd-render/1.0 (github.com/tech-peopleofodisha/zd-render)"}
CACHE = os.environ.get("PH_CACHE", os.path.expanduser("~/.cache/polyhaven"))
_online = None


def _get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def _fetch(url, path):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = _get(url, timeout=600)
        tmp = path + ".part"
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    return path


def online():
    global _online
    if _online is None:
        if os.environ.get("PH_OFFLINE"):
            _online = False
        else:
            try:
                _get(f"{API}/info/Television_01", timeout=8)
                _online = True
            except Exception:
                _online = False
    return _online


def _files(aid):
    p = f"{CACHE}/{aid}/files.json"
    if not os.path.exists(p):
        if not online():
            return None
        _fetch(f"{API}/files/{aid}", p)
    with open(p) as fh:
        return json.load(fh)


def model_path(aid, res="1k"):
    f = _files(aid)
    if not f:
        return None
    g = f["gltf"][res]["gltf"]
    d = f"{CACHE}/{aid}/gltf_{res}"
    try:
        for rel, inc in g.get("include", {}).items():
            _fetch(inc["url"], f"{d}/{rel}")
        return _fetch(g["url"], f"{d}/{os.path.basename(g['url'])}")
    except Exception as e:
        print("polyhaven model failed", aid, e)
        return None


def texture_paths(aid, res="1k"):
    f = _files(aid)
    if not f:
        return None
    out = {}
    for key, name in (("Diffuse", "diff"), ("Rough", "rough"), ("nor_gl", "nor")):
        if key in f and res in f[key]:
            node = f[key][res].get("jpg") or f[key][res].get("png")
            try:
                out[name] = _fetch(node["url"], f"{CACHE}/{aid}/tex_{res}/{os.path.basename(node['url'])}")
            except Exception as e:
                print("polyhaven texture failed", aid, key, e)
    return out or None


def hdri_path(aid, res="2k"):
    f = _files(aid)
    if not f:
        return None
    node = f["hdri"][res]["hdr"]
    try:
        return _fetch(node["url"], f"{CACHE}/{aid}/{os.path.basename(node['url'])}")
    except Exception as e:
        print("polyhaven hdri failed", aid, e)
        return None


# --------------------------------------------------------------------------------------------- Blender side
def model(aid, loc=(0, 0, 0), rot_z=0.0, scale=1.0, res="1k", fallback=(0.5, 0.5, 0.5), fallback_color="#8a8a8a",
          name=None):
    """Import a Poly Haven model with its base at `loc`. Offline: a box of size `fallback` (x, y, z metres)."""
    import bpy
    import zd3
    root = zd3.empty(name or aid, loc)
    root.rotation_euler = (0, 0, rot_z)
    root.scale = (scale, scale, scale)
    path = model_path(aid, res)
    if path:
        import addon_utils
        addon_utils.enable("io_scene_gltf2", default_set=True)
        before = set(bpy.data.objects.keys())
        bpy.ops.import_scene.gltf(filepath=path)
        for k in set(bpy.data.objects.keys()) - before:
            o = bpy.data.objects[k]
            if o.parent is None:
                o.parent = root
        try:
            from mathutils import Vector
            bpy.context.view_layer.update()
            pts = [o.matrix_world @ Vector(c) for k in set(bpy.data.objects.keys()) - before
                   for o in [bpy.data.objects[k]] if o.type == "MESH" for c in o.bound_box]
            lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
            print("polyhaven model ok", aid, "size", tuple(round(v, 2) for v in hi - lo), "base z", round(lo.z, 2))
        except Exception as e:
            print("polyhaven model ok", aid, "(size unknown)", e)
        return root
    x, y, z = fallback
    b = zd3.box(f"{name or aid}_standin", (x, y, z), (0, 0, z / 2), zd3.material(f"{aid}_standin", fallback_color, 0.6))
    b.parent = root
    return root


def texture(aid, scale=1.0, res="1k", fallback="#888888", rough=0.6, tint=None, name=None):
    """A material from a Poly Haven texture, box-projected in object space (no UVs needed).
    `scale`: texture repeats per metre. Offline: a plain material of colour `fallback`."""
    import bpy
    import zd3
    paths = texture_paths(aid, res)
    if not paths or "diff" not in paths:
        return zd3.material(name or f"{aid}_plain", fallback, rough)
    m = bpy.data.materials.new(name or aid)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def img(path, noncolor):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path, check_existing=True)
        n.projection = "BOX"; n.projection_blend = 0.25
        if noncolor:
            n.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n
    d = img(paths["diff"], False)
    if tint:
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[7].default_value = (*zd3.hexrgb(tint)[:3], 1.0)
        nt.links.new(d.outputs["Color"], mix.inputs[6]); nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        nt.links.new(d.outputs["Color"], bsdf.inputs["Base Color"])
    if "rough" in paths:
        r = img(paths["rough"], True); nt.links.new(r.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = rough
    if "nor" in paths:
        n = img(paths["nor"], True)
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.8
        nt.links.new(n.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def hdri(aid, strength=1.0, rot_z=0.0, res="2k"):
    """Light the world with a Poly Haven HDRI. Offline: leaves the world as it is. Returns True if loaded."""
    import bpy
    import math
    path = hdri_path(aid, res)
    if not path:
        return False
    w = bpy.context.scene.world
    nt = w.node_tree
    bg = nt.nodes["Background"]
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(path, check_existing=True)
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(rot_z))
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    return True


def prefetch(listfile):
    n = 0
    for line in open(listfile):
        line = line.strip()
        if not line.startswith("ph:"):
            continue
        parts = line.split(":")
        kind, aid = parts[1], parts[2]
        res = parts[3] if len(parts) > 3 else ("2k" if kind == "hdri" else "1k")
        ok = {"model": model_path, "texture": texture_paths, "hdri": hdri_path}[kind](aid, res)
        print("prefetch", kind, aid, res, "ok" if ok else "FAILED")
        n += 1
    print("prefetched", n)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "prefetch":
        prefetch(sys.argv[2])
