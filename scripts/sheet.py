"""Contact sheet of preview stills: python3 scripts/sheet.py <folder of s_####.png> <out.jpg>"""
import glob, sys
from PIL import Image, ImageDraw
fs = sorted(glob.glob(f"{sys.argv[1]}/s_*.png"))
ims = [Image.open(f).convert("RGB") for f in fs]
w, h = ims[0].size; cols = 8; rows = (len(ims) + cols - 1) // cols
s = Image.new("RGB", (w * cols, h * rows))
for i, (f, im) in enumerate(zip(fs, ims)):
    x, y = (i % cols) * w, (i // cols) * h
    s.paste(im, (x, y)); ImageDraw.Draw(s).text((x + 6, y + 6), f"{i}  f{f[-8:-4]}", fill=(255, 255, 0))
s.save(sys.argv[2], quality=88)
print(len(ims), "stills ->", sys.argv[2])
