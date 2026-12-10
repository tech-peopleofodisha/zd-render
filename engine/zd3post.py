"""No whoosh on camera moves: only sounds for things that happen (rumble, boom, click, pop).
Finish a zd3 render: frames -> 1080x1920 -> captions -> voice + music bed + SFX -> -14 LUFS MP4 (one encode).

python3 -I engine/zd3post.py spec.json   (spec takes "frames" or "video")
spec = {
  "frames": "work/frames/f_%04d.png", "fps": 30, "out": "out/video.mp4",
  "voice": "videos/NAME/vo.wav",
  "chunks": [{"text": "In 1962,", "t0": 0.0}, ...],          # caption chunk starts (from the voice timing)
  "sfx": [{"type": "rumble", "at": 0.98}, {"type": "pop", "at": 2.3}],
  "music": {"bpm": 84, "under_voice_db": 18}               # the bed sits under the voice peaks
}
"""
import json, sys, os, subprocess, math
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

spec = json.load(open(sys.argv[1]))
fps = spec.get("fps", 30); out = spec["out"]
work = os.path.splitext(out)[0] + "_work"; os.makedirs(work, exist_ok=True)
if spec.get("video"):                      # a joined render (e.g. from the CI render farm) instead of a frames folder
    pk = subprocess.run(["ffmpeg", "-v", "error", "-i", spec["video"], "-map", "0:v:0", "-c", "copy", "-f", "framecrc", "-"],
                        capture_output=True, text=True, check=True).stdout
    nf = sum(1 for ln in pk.splitlines() if ln and not ln.startswith("#"))
    src = ["-i", spec["video"]]
else:
    fdir = os.path.dirname(spec["frames"])
    nf = len([f for f in os.listdir(fdir) if f.endswith(".png")])
    src = ["-framerate", str(fps), "-start_number", str(spec.get("start_number", 1)), "-i", spec["frames"]]
dur = nf / fps
SR = 48000; N = int(dur * SR) + 1


def db(x): return 10 ** (x / 20)


v, sr = sf.read(spec["voice"]); v = v if v.ndim == 1 else v.mean(1)
if sr != SR:
    v = np.interp(np.arange(int(len(v) * SR / sr)) / SR, np.arange(len(v)) / sr, v)
voice = np.zeros(N); voice[:min(N, len(v))] = v[:N]

rng = np.random.default_rng(5)


def lowpass(x, a):
    o = np.zeros_like(x); acc = 0.0
    for j in range(len(x)):
        acc += a * (x[j] - acc); o[j] = acc
    return o


def pluck(freq, length=1.0, decay=0.996):
    n = int(SR / freq); buf = rng.uniform(-1, 1, n); o = np.zeros(int(length * SR))
    for i in range(len(o)):
        o[i] = buf[i % n]; buf[i % n] = decay * 0.5 * (buf[i % n] + buf[(i + 1) % n])
    return o * np.exp(-np.linspace(0, 4, len(o)))


music = np.zeros(N); m = spec.get("music")
if m:
    beat = 60 / m.get("bpm", 84); notes = [220.0, 261.6, 293.7, 329.6, 392.0, 440.0]
    pos, k = 0.0, 0
    while pos < dur:
        f = notes[[0, 2, 4, 3, 1, 4, 5, 2][k % 8]] * (0.5 if k % 4 == 0 else 1)
        p = pluck(f, 1.0); i = int(pos * SR); music[i:i + len(p)] += p[:max(0, N - i)] * (1.0 if k % 2 == 0 else 0.6)
        pos += beat / 2; k += 1
    # set the bed so its loud parts sit under_voice_db below the voice's loud parts
    def p90(x):
        w = int(0.05 * SR); r = np.sqrt(np.convolve(x ** 2, np.ones(w) / w, "same")); return np.percentile(r[r > 1e-4], 90)
    music *= p90(voice) / (p90(music) + 1e-9) * db(-m.get("under_voice_db", 18))


def sfx_clip(kind, length=1.0):
    if kind == "whoosh":
        L = int(0.45 * SR); nz = rng.normal(0, 1, L); env = np.sin(np.linspace(0, math.pi, L)) ** 2
        o = np.zeros(L); acc = 0.0
        for j in range(L):
            acc += (0.01 + 0.12 * env[j]) * (nz[j] - acc); o[j] = acc
        return o * env * 0.8
    if kind == "rumble":            # rocket engine: low filtered noise that swells
        L = int(2.6 * SR); nz = rng.normal(0, 1, L); tt = np.arange(L) / SR
        o = lowpass(lowpass(nz, 0.02), 0.05) * np.minimum(1, tt / 0.5) * np.minimum(1, (2.6 - tt) / 0.6)
        return o / (np.abs(o).max() + 1e-9) * 0.9
    if kind == "boom":              # explosion: thump plus a noisy tail
        L = int(1.6 * SR); tt = np.arange(L) / SR; nz = rng.normal(0, 1, L)
        o = np.sin(2 * np.pi * (70 - 30 * tt) * tt) * np.exp(-5 * tt) + lowpass(nz, 0.06) * np.exp(-3.2 * tt) * 2.5
        return o / (np.abs(o).max() + 1e-9)
    if kind == "click":
        L = int(0.05 * SR); tt = np.arange(L) / SR
        return rng.normal(0, 1, L) * np.exp(-90 * tt) * 0.6
    if kind == "pop":
        L = int(0.14 * SR); tt = np.arange(L) / SR
        return np.sin(2 * np.pi * (900 - 3000 * tt) * tt) * np.exp(-28 * tt) * 0.5
    if kind == "ring":              # electric alarm bell: a hammer striking a gong about 18 times a second
        L = int(length * SR); tt = np.arange(L) / SR; ph_ = (tt * 18.0) % 1.0
        tone = sum(a * np.sin(2 * np.pi * f * tt) for f, a in ((1180, 1.0), (2870, 0.55), (4410, 0.3), (6200, 0.15)))
        o = tone * (0.35 + np.exp(-ph_ * 9)) * np.minimum(1, tt / 0.02) * np.minimum(1, (length - tt) / 0.25)
        return o / (np.abs(o).max() + 1e-9) * 0.7
    if kind == "thud":              # elevator car jolting to a stop: low thump and a metal clank
        L = int(1.2 * SR); tt = np.arange(L) / SR; nz = rng.normal(0, 1, L)
        o = np.sin(2 * np.pi * (58 - 18 * tt) * tt) * np.exp(-6 * tt) * 1.2
        o += sum(a * np.sin(2 * np.pi * f * tt) * np.exp(-d * tt) for f, a, d in ((340, 0.5, 9), (812, 0.35, 12), (1630, 0.2, 16)))
        o += lowpass(nz, 0.15) * np.exp(-25 * tt) * 3
        return o / (np.abs(o).max() + 1e-9)
    if kind == "static":            # intercom speaker hiss and crackle with nobody on the line
        L = int(length * SR); tt = np.arange(L) / SR; nz = rng.normal(0, 1, L)
        hiss = nz - lowpass(nz, 0.25); crack = (rng.random(L) > 0.9993) * rng.normal(0, 4, L)
        o = (hiss * 0.5 + crack) * np.minimum(1, tt / 0.03) * np.minimum(1, (length - tt) / 0.08)
        return o / (np.abs(o).max() + 1e-9) * 0.6
    if kind == "scrape":            # elevator doors forced apart a few inches: grinding metal
        L = int(length * SR); tt = np.arange(L) / SR; nz = rng.normal(0, 1, L)
        o = lowpass(nz, 0.08) * (0.6 + 0.4 * np.sin(2 * np.pi * 7 * tt)) * np.minimum(1, tt / 0.08) * np.minimum(1, (length - tt) / 0.15)
        o += 0.25 * np.sin(2 * np.pi * (420 + 60 * np.sin(2 * np.pi * 3 * tt)) * tt) * np.minimum(1, tt / 0.1) * np.minimum(1, (length - tt) / 0.15)
        return o / (np.abs(o).max() + 1e-9) * 0.8
    if kind == "rattle":            # a locked hatch shoved from below: a few short metal knocks
        L = int(0.6 * SR); o = np.zeros(L)
        for k_, at_ in enumerate((0.0, 0.11, 0.19, 0.33, 0.41)):
            i0 = int(at_ * SR); tt = np.arange(L - i0) / SR
            o[i0:] += (0.8 if k_ % 2 == 0 else 0.5) * sum(np.sin(2 * np.pi * f * tt) * np.exp(-d * tt) for f, d in ((520, 40), (1340, 55), (2650, 70)))
        return o / (np.abs(o).max() + 1e-9) * 0.7
    if kind == "flicker":           # lights blinking: an electric buzz cut in and out
        L = int(length * SR); tt = np.arange(L) / SR
        gate = ((tt > 0.0) & (tt < 0.12)) | ((tt > 0.22) & (tt < 0.3)) | (tt > 0.42)
        o = np.sign(np.sin(2 * np.pi * 120 * tt)) * 0.3 + np.sin(2 * np.pi * 240 * tt) * 0.2
        o = o * gate * np.minimum(1, (length - tt) / 0.1)
        return o / (np.abs(o).max() + 1e-9) * 0.5
    return np.zeros(1)


sfx = np.zeros(N)
for s in spec.get("sfx", []):
    c = sfx_clip(s["type"], s.get("len", 1.0)); i = max(0, int((s["at"] - (0.22 if s["type"] == "whoosh" else 0)) * SR))
    sfx[i:i + len(c)] += c[:max(0, N - i)] * db(s.get("gain_db", 0))
mix = voice + music + sfx * db(spec.get("sfx_gain_db", -10))
mix /= max(1.0, np.abs(mix).max() / 0.95)
sf.write(f"{work}/mix_raw.wav", mix, SR)
meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", f"{work}/mix_raw.wav", "-af", "loudnorm=I=-14:TP=-2:LRA=11:print_format=json",
                       "-f", "null", "-"], capture_output=True, text=True).stderr
mj = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
ln = (f"loudnorm=I=-14:TP=-2:LRA=11:measured_I={mj['input_i']}:measured_TP={mj['input_tp']}:"
      f"measured_LRA={mj['input_lra']}:measured_thresh={mj['input_thresh']}:offset={mj['target_offset']}:linear=true")
# loudnorm resamples to 192 kHz; bring it back to 48 kHz and hold peaks under -2 dB so the AAC encode can't clip
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{work}/mix_raw.wav", "-af", ln + ",aresample=48000,alimiter=limit=0.79:level=false",
                "-ar", "48000", f"{work}/mix.wav"], check=True)

# captions: white bold, black edge, lower third
_here = os.path.dirname(os.path.abspath(__file__))
FONT = next(p for p in (os.environ.get("ZD_FONT", ""), os.path.join(_here, "..", "fonts", "OpenSans.ttf"),
                        "/usr/share/fonts/truetype/google-fonts/ofl/opensans/OpenSans[wdth,wght].ttf") if p and os.path.exists(p))
W, H, CY = 1080, 1920, spec.get("caption_y", 1500)
font = ImageFont.truetype(FONT, spec.get("caption_px", 76)); font.set_variation_by_name("Bold")
chunks = spec["chunks"]
pngs = []
for i, ch in enumerate(chunks):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    sh = Image.new("L", (W, H), 0); ds = ImageDraw.Draw(sh)
    ds.text((W / 2, CY + 4), ch["text"], font=font, fill=170, anchor="mm", stroke_width=5, stroke_fill=170)
    sh = sh.filter(ImageFilter.GaussianBlur(5)); img.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), sh)
    d.text((W / 2, CY), ch["text"], font=font, fill=(255, 255, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, 255))
    p = f"{work}/cap_{i:02d}.png"; img.save(p)
    t1 = chunks[i + 1]["t0"] if i + 1 < len(chunks) else dur
    pngs.append((p, ch["t0"], t1))

inputs = list(src)
for p, _, _ in pngs:
    inputs += ["-i", p]
inputs += ["-i", f"{work}/mix.wav"]
fc = "[0:v]scale=1080:1920:flags=lanczos,unsharp=5:5:1.0[v0]"
last = "v0"
for k, (p, a, b) in enumerate(pngs):
    fc += f";[{last}][{k + 1}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[v{k + 1}]"; last = f"v{k + 1}"
tmp = out + ".tmp.mp4"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", f"[{last}]", "-map", f"{len(pngs) + 1}:a",
                "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(fps),
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", tmp], check=True)


def lufs(path):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(e[e.rindex("I:"):].split()[1])


gap = -14.0 - lufs(tmp)
if abs(gap) > 0.3:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", f"volume={gap:.2f}dB,alimiter=limit=0.84:level=disabled",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp + ".2.mp4"], check=True)
    os.replace(tmp + ".2.mp4", tmp)
os.replace(tmp, out)
print("done", out, round(dur, 2), "s", "LUFS", round(lufs(out), 1))
