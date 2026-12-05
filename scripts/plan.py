"""Split one render into frame ranges for the CI matrix. Reads render.json, prints GitHub step outputs."""
import json, os
cfg = json.load(open("render.json"))
v = cfg["video"]
T = json.load(open(f"videos/{v}/timing.json"))
NF = int(round(T["dur"] * 30))
f0 = int(cfg.get("f0") or 1); f1 = int(cfg.get("f1") or NF)
n = f1 - f0 + 1
parts = max(1, min(int(cfg.get("parts", 20)), n))
edges = [f0 + round(i * n / parts) for i in range(parts + 1)]
m = [dict(i=f"{i:02d}", video=v, f0=edges[i], f1=edges[i + 1] - 1,
          res=int(cfg.get("res", 1080)), samples=int(cfg.get("samples", 8))) for i in range(parts)]
print("matrix=" + json.dumps(m))
print("video=" + v)
print("tag=r-" + os.environ.get("GITHUB_SHA", "local")[:7] + "-" + v)
