import math, sys
from PIL import Image, ImageDraw
im = Image.open(sys.argv[1]).convert("RGB")
x0f, y0f, x1f, y1f = 10, 7, 634, 625
cx, cy = (x0f + x1f) / 2, (y0f + y1f) / 2
HALF = 2 + 2 * math.sqrt(2); sx, sy = (x1f - x0f) / (2 * HALF), (y1f - y0f) / (2 * HALF)
r2 = math.sqrt(0.5)
V = {"0": 0, ".41": 2*r2-1, ".59": 2-2*r2, ".71": r2, "1": 1, "1.29": 2-r2, "1.41": 2*r2, "1.71": 1+r2, "2": 2, "2.12": 3*r2, "2.41": 1+2*r2, "2.71": 2+r2,
     "2.83": 4*r2, "3": 3, "3.12": 1+3*r2, "3.41": 2+2*r2, "3.71": 3+r2, "3.83": 1+4*r2, "4": 4, "4.12": 2+3*r2, "4.41": 3+2*r2, "4.83": HALF}
xr = (float(sys.argv[3]), float(sys.argv[4])); yr = (float(sys.argv[5]), float(sys.argv[6])); Z = int(sys.argv[7])
X0, X1 = cx + xr[0] * sx, cx + xr[1] * sx; Y0, Y1 = cy - yr[1] * sy, cy - yr[0] * sy
crop = im.crop((int(X0), int(Y0), int(X1) + 1, int(Y1) + 1)).resize(((int(X1) - int(X0) + 1) * Z, (int(Y1) - int(Y0) + 1) * Z), Image.LANCZOS)
d = ImageDraw.Draw(crop, "RGBA")
for k, v in V.items():
    if xr[0] - 0.01 <= v <= xr[1] + 0.01:
        X = (cx + v * sx - int(X0)) * Z; d.line([(X, 0), (X, crop.height)], fill=(0, 110, 255, 90), width=1); d.text((X + 2, 2), k, fill=(0, 70, 220, 255))
    if yr[0] - 0.01 <= v <= yr[1] + 0.01:
        Y = (cy - v * sy - int(Y0)) * Z; d.line([(0, Y), (crop.width, Y)], fill=(255, 60, 0, 90), width=1); d.text((2, Y + 2), k, fill=(220, 40, 0, 255))
crop.save(sys.argv[2]); print(crop.size)
