"""Split one render into frame ranges for the CI matrix. Reads render.json, prints GitHub step outputs."""
import json, os
cfg = json.load(open("render.json"))
v = cfg["video"]
T = json.load(open(f"videos/{v}/timing.json"))
NF = int(round(T["dur"] * 30))
f0 = int(cfg.get("f0") or 1); f1 = int(cfg.get("f1") or NF)
n = f1 - f0 + 1
parts = max(1, min(int(cfg.get("parts", 20)), n))
# interleave: part i renders f0+i, f0+i+parts, ...  so slow stretches (close-ups, sky) are shared by every runner
m = [dict(i=f"{i:02d}", video=v, f0=f0, f1=f1, every=parts, offset=i, n=len(range(f0 + i, f1 + 1, parts)),
          res=int(cfg.get("res", 1080)), samples=int(cfg.get("samples", 8))) for i in range(parts)]
if cfg.get("mode") == "chunks":     # quick check: one still per caption chunk on one runner, as a contact sheet
    m = [dict(i="00", video=v, mode="chunks", f0=0, f1=0, every=1, offset=0, n=0,
              res=int(cfg.get("res", 360)), samples=int(cfg.get("samples", 8)))]
print("matrix=" + json.dumps(m))
print("mode=" + cfg.get("mode", "anim"))
print("video=" + v)
print("tag=r-" + os.environ.get("GITHUB_SHA", "local")[:7] + "-" + v)
