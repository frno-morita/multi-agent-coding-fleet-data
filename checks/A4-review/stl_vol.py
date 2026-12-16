"""A4-review: total signed volume and bbox of an STL (binary or ASCII), by the
divergence theorem over its triangles as written. Stdlib only; python3 -I."""
import struct
import sys

data = open(sys.argv[1], "rb").read()
tris = []
if data[:5] == b"solid" and b"facet" in data[:400]:
    vs = []
    for line in data.decode("ascii", "replace").splitlines():
        t = line.split()
        if t and t[0] == "vertex":
            vs.append(tuple(float(x) for x in t[1:4]))
    tris = [vs[i:i + 3] for i in range(0, len(vs) - 2, 3)]
    kind = "ascii"
else:
    (n,) = struct.unpack_from("<I", data, 80)
    for i in range(n):
        f = struct.unpack_from("<12f", data, 84 + 50 * i)
        tris.append((f[3:6], f[6:9], f[9:12]))
    kind = "binary-f32"
vol = 0.0
for a, b, c in tris:
    vol += (a[0] * (b[1] * c[2] - c[1] * b[2]) - a[1] * (b[0] * c[2] - c[0] * b[2]) + a[2] * (b[0] * c[1] - c[0] * b[1])) / 6.0
xs = [p[0] for t in tris for p in t]
ys = [p[1] for t in tris for p in t]
print(f"  stl[{kind}] tris={len(tris)} volume={vol:.9f} x=[{min(xs)!r},{max(xs)!r}] y=[{min(ys)!r},{max(ys)!r}]")
