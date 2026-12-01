"""Yatak odasi 3B modeli: oda.glb ve oda.html uretir.

Olculer videodan goz karari tahmin edildi. Gercek olculeri asagidaki
sabitlere yazip `python model.py` calistirmak yeterli.
Eksenler (metre): x = dogu, y = yukari, z = guney. Pencere duvari z = 0.
"""
import base64, io, json, math, os, struct
import numpy as np
from PIL import Image, ImageDraw

W = 3.10      # oda genisligi (pencere duvari)
L = 3.40      # ana bolum derinligi
H = 2.65      # tavan yuksekligi
PW = 1.15     # giris koridoru genisligi
PL = 1.30     # giris koridoru uzunlugu
PX = W - PW   # koridorun bati duvari
ZD = L + PL   # kapi duvari

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- malzemeler
materials, mat_index, textures = [], {}, []


def lin(c):
    return [((v / 255) / 12.92) if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4 for v in c]


def mat(name, rgb=(255, 255, 255), rough=0.85, metal=0.0, alpha=1.0, emit=None, double=False, tex=None):
    m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": lin(rgb) + [alpha],
         "roughnessFactor": rough, "metallicFactor": metal}}
    if alpha < 1:
        m["alphaMode"] = "BLEND"
    if emit:
        m["emissiveFactor"] = lin(emit)
    if double:
        m["doubleSided"] = True
    if tex is not None:
        b = io.BytesIO()
        tex.save(b, "PNG", optimize=True)
        textures.append(b.getvalue())
        m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": len(textures) - 1}
    mat_index[name] = len(materials)
    materials.append(m)


def planks(base, n, size=1024, vary=14, seam=True):
    """Ahsap dokusu: tahtalar dikey (z yonunde) uzanir."""
    img = np.zeros((size, size, 3), float)
    pw = size / n
    for i in range(n):
        x0, x1 = int(i * pw), int((i + 1) * pw)
        cut = int(rng.integers(0, size))
        for a, b in ((0, cut), (cut, size)):
            img[a:b, x0:x1] = np.array(base) + rng.normal(0, vary * 0.5)
        grain = np.convolve(rng.normal(0, 1, x1 - x0 + 8), np.ones(5) / 5, "same")[4:4 + x1 - x0]
        y = np.arange(size)
        wob = (np.sin(y / size * 2 * math.pi * int(rng.integers(1, 4)) + rng.random() * 6) * 4).astype(int)
        for k in range(size):
            img[k, x0:x1] += np.roll(grain, wob[k])[:, None] * vary * 0.8
        if seam:
            img[:, x0:x0 + 2] -= 28
            img[cut:cut + 2, x0:x1] -= 22
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS)


def marble():
    im = Image.new("RGB", (512, 512), (222, 221, 218))
    d = ImageDraw.Draw(im)
    for _ in range(14):
        p = rng.random(2) * 512
        pts = [tuple(p)]
        for _ in range(12):
            p = p + rng.normal(0, 22, 2) + (18, 12)
            pts.append(tuple(p))
        d.line(pts, fill=(176, 176, 178), width=int(rng.integers(1, 3)))
    d.rectangle([0, 0, 511, 511], outline=(160, 158, 154), width=2)
    return im


def noise(base, amp):
    a = np.array(base) + rng.normal(0, amp, (256, 256, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


mat("duvar", (229, 224, 212), 0.95)
mat("tavan", (239, 237, 232), 0.95)
mat("parke", tex=planks((184, 146, 102), 10), rough=0.45)
mat("mermer", tex=marble(), rough=0.25)
mat("mese", tex=planks((200, 167, 120), 5, vary=8, seam=False), rough=0.55)
mat("besik_ahsap", tex=planks((204, 168, 126), 4, vary=7, seam=False), rough=0.5)
mat("hali", tex=noise((226, 221, 209), 7), rough=1.0)
mat("govde", (205, 198, 186), 0.6)
mat("govde_koyu", (170, 163, 151), 0.7)
mat("cekmece_ic", (58, 50, 44), 0.9)
mat("kumas", (208, 201, 189), 1.0)
mat("yorgan", (242, 241, 238), 0.95)
mat("carsaf", (233, 230, 222), 0.95)
mat("kapi", (188, 182, 168), 0.4)
mat("kasa", (150, 143, 130), 0.5)
mat("metal", (196, 196, 198), 0.3, 1.0)
mat("siyah", (36, 33, 31), 0.4, 0.4)
mat("altin", (205, 168, 92), 0.3, 1.0)
mat("ayna", (205, 214, 216), 0.06, 0.65, emit=(96, 100, 100))
mat("pembe", (206, 152, 142), 0.8)
mat("bez", (206, 190, 186), 1.0)
mat("beyaz_plastik", (236, 236, 232), 0.35)
mat("tul", (240, 237, 229), 1.0, alpha=0.62, double=True, emit=(70, 66, 56))
mat("stor", (244, 232, 205), 1.0, emit=(176, 160, 128), double=True)
mat("pencere", (116, 103, 90), 0.5)
mat("cam", (250, 244, 225), 0.2, emit=(205, 192, 165))
mat("ampul", (255, 252, 240), 0.3, emit=(255, 248, 228))
mat("isik_oyugu", (150, 152, 158), 0.9)

# ---------------------------------------------------------------- geometri
groups = {}
current = None


def group(name):
    global current
    current = groups.setdefault(name, {})


def add(m, pos, nrm, uv, idx):
    g = current.setdefault(m, {"p": [], "n": [], "t": [], "i": [], "c": 0})
    g["p"].append(np.asarray(pos, np.float32))
    g["n"].append(np.asarray(nrm, np.float32))
    g["t"].append(np.asarray(uv, np.float32))
    g["i"].append(np.asarray(idx, np.uint32) + g["c"])
    g["c"] += len(pos)


def quad(m, p0, p1, p2, p3, uv=None):
    """Kose sirasi on yuzden bakinca saat yonunun tersi."""
    p = np.array([p0, p1, p2, p3], float)
    n = np.cross(p[1] - p[0], p[3] - p[0])
    n /= np.linalg.norm(n)
    if uv is None:
        a = p[1] - p[0]
        b = p[3] - p[0]
        u, v = np.linalg.norm(a), np.linalg.norm(b)
        uv = [(0, 0), (u, 0), (u, v), (0, v)]
    add(m, p, [n] * 4, uv, [0, 1, 2, 0, 2, 3])


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def box(m, lo, hi, R=None, pivot=(0, 0, 0)):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    faces = [
        [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],
        [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
        [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
        [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
    ]
    for k, f in enumerate(faces):
        p = np.array(f, float)
        # ust yuzde ahsap damari kutunun uzun kenari boyunca
        if k in (2, 3):
            long_x = (x1 - x0) > (z1 - z0)
            uv = [(q[2], q[0]) if long_x else (q[0], q[2]) for q in p]
        elif k < 2:
            uv = [(q[2], q[1]) for q in p]
        else:
            uv = [(q[0], q[1]) for q in p]
        if R is not None:
            p = (p - pivot) @ R.T + pivot
        quad(m, *p, uv=uv)


def smooth_normals(p, idx):
    tri = idx.reshape(-1, 3)
    fn = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]])
    _, weld = np.unique(np.round(p, 4), axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    acc = np.zeros((weld.max() + 1, 3))
    for k in range(3):
        np.add.at(acc, weld[tri[:, k]], fn)
    n = acc[weld]
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    ln[ln == 0] = 1
    n = n / ln
    n[(np.abs(n).sum(1) == 0)] = (0, 1, 0)
    return n


def grid(m, P, flip=False):
    """P: (satir, sutun, 3) nokta izgarasi."""
    r, c, _ = P.shape
    p = P.reshape(-1, 3)
    i = np.arange(r * c).reshape(r, c)
    a, b, cc, d = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
    idx = np.stack([a, b, cc, a, cc, d], -1).reshape(-1)
    if flip:
        idx = idx.reshape(-1, 3)[:, ::-1].reshape(-1)
    add(m, p, smooth_normals(p, idx), p[:, [0, 2]], idx)


def rbox(m, lo, hi, r, seg=2, puff=None):
    """Kenarlari yuvarlatilmis kutu (yastik, minder, yorgan)."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    c, h = (lo + hi) / 2, (hi - lo) / 2
    r = min(r, h.min() * 0.999)

    def samples(a):
        inner = h[a] - r
        edge = np.array([0, 0.08, 0.3, 0.62]) * r
        n = max(seg, int(inner * 2 / (0.025 if puff else 0.5)))
        return np.concatenate([-h[a] + edge, np.linspace(-inner, inner, n + 1), h[a] - edge[::-1]])

    parts_p, parts_i, off = [], [], 0
    for axis in range(3):
        for sign in (-1, 1):
            u, v = (axis + 1) % 3, (axis + 2) % 3
            su, sv = samples(u), samples(v)
            U, V = np.meshgrid(su, sv)
            P = np.zeros(U.shape + (3,))
            P[..., u], P[..., v], P[..., axis] = U, V, sign * h[axis]
            q = np.clip(P, -(h - r), h - r)
            d = P - q
            d /= np.linalg.norm(d, axis=2, keepdims=True)
            P = q + d * r + c
            if puff:
                w = np.clip(d[..., 1], 0, 1)
                P[..., 1] += w * puff(P[..., 0], P[..., 2])
            rows, cols = U.shape
            i = np.arange(rows * cols).reshape(rows, cols) + off
            a, b, cc, dd = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
            idx = np.stack([a, b, cc, a, cc, dd], -1).reshape(-1, 3)
            if sign < 0:
                idx = idx[:, ::-1]
            parts_p.append(P.reshape(-1, 3))
            parts_i.append(idx.reshape(-1))
            off += rows * cols
    p, idx = np.concatenate(parts_p), np.concatenate(parts_i)
    add(m, p, smooth_normals(p, idx), p[:, [0, 2]], idx)


def cyl(m, a, b, r0, r1=None, n=20, caps=True):
    a, b = np.array(a, float), np.array(b, float)
    r1 = r0 if r1 is None else r1
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0))
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    t = np.linspace(0, 2 * math.pi, n + 1)
    ring = np.cos(t)[:, None] * u + np.sin(t)[:, None] * v
    grid(m, np.stack([a + ring * r0, b + ring * r1]))
    if caps:
        for c, r, nn in ((a, r0, -d), (b, r1, d)):
            pts = np.vstack([c, c + ring * r])
            idx = []
            for k in range(1, n + 1):
                idx += [0, k + 1, k] if np.dot(nn, d) < 0 else [0, k, k + 1]
            add(m, pts, [nn] * len(pts), pts[:, [0, 2]], idx)


def torus(m, c, R, r, normal_axis=2, n=64, k=12):
    t = np.linspace(0, 2 * math.pi, n + 1)
    s = np.linspace(0, 2 * math.pi, k + 1)
    T, S = np.meshgrid(t, s)
    P = np.zeros(T.shape + (3,))
    u, v = [i for i in range(3) if i != normal_axis]
    P[..., u] = (R + r * np.cos(S)) * np.cos(T)
    P[..., v] = (R + r * np.cos(S)) * np.sin(T)
    P[..., normal_axis] = r * np.sin(S)
    grid(m, P + c, flip=(normal_axis == 1))


def sphere(m, c, rx, ry, rz, n=18):
    t = np.linspace(0, 2 * math.pi, n * 2 + 1)
    s = np.linspace(-math.pi / 2, math.pi / 2, n + 1)
    T, S = np.meshgrid(t, s)
    P = np.stack([rx * np.cos(S) * np.cos(T), ry * np.sin(S), rz * np.cos(S) * np.sin(T)], -1)
    grid(m, P + c, flip=True)


# ---------------------------------------------------------------- oda kabugu
group("Zemin")
for x0, x1, z0, z1 in ((0, W, 0, L), (PX, W, L, ZD)):
    quad("parke", (x0, 0, z1), (x1, 0, z1), (x1, 0, z0), (x0, 0, z0),
         uv=[(x0 / 2, z1 / 2), (x1 / 2, z1 / 2), (x1 / 2, z0 / 2), (x0 / 2, z0 / 2)])
# kapi disindaki hol (mermer)
quad("mermer", (PX - 0.15, 0, ZD + 0.9), (W + 0.1, 0, ZD + 0.9), (W + 0.1, 0, ZD + 0.1), (PX - 0.15, 0, ZD + 0.1),
     uv=[(0, 1.4), (2.4, 1.4), (2.4, 0), (0, 0)])
box("beyaz_plastik", (PX + 0.1, 0, ZD), (W - 0.1, 0.012, ZD + 0.1))

# Duvarlar tek yuzlu: disaridan bakinca gorunmez, icerisi gorunur.
group("Duvarlar")


def wall(a, b, y0=0.0, y1=H):
    """a->b (x,z); iceriden bakinca soldan saga."""
    quad("duvar", (a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1]))


wall((0, 0), (W, 0))          # kuzey (pencere)
wall((W, 0), (W, ZD))         # dogu
wall((0, L), (0, 0))          # bati (yatak basi)
wall((PX, L), (0, L))         # guney (sifonyer)
wall((PX, ZD), (PX, L))       # koridor bati
DX0, DX1, DH = PX + 0.12, W - 0.10, 2.12
wall((W, ZD), (DX1, ZD))
wall((DX0, ZD), (PX, ZD))
wall((DX1, ZD), (DX0, ZD), DH, H)

# dogu duvarindaki kolon
box("duvar", (W - 0.26, 0, 0.82), (W, H, 1.27))

# supurgelik
for lo, hi in (((0, 0, 0), (0.012, 0.07, L)), ((0, 0, L - 0.012), (PX, 0.07, L)),
               ((PX, 0, L), (PX + 0.012, 0.07, ZD)), ((W - 0.012, 0, 1.27), (W, 0.07, ZD))):
    box("mese", lo, hi)


def plate(x, y, z, face, kind="priz"):
    """Duvardaki priz / anahtar. face: duvardan odaya dogru +1 / -1 (x ekseni)."""
    box("beyaz_plastik", (min(x, x + 0.012 * face), y - 0.042, z - 0.042), (max(x, x + 0.012 * face), y + 0.042, z + 0.042))
    if kind == "priz":
        cyl("govde_koyu", (x + 0.012 * face, y, z), (x + 0.015 * face, y, z), 0.022)
    else:
        box("govde", (min(x + 0.012 * face, x + 0.018 * face), y - 0.028, z - 0.022),
            (max(x + 0.012 * face, x + 0.018 * face), y + 0.028, z + 0.022))


plate(PX, 1.10, L + 0.62, 1, "anahtar")
plate(PX, 0.36, L + 0.50, 1)
plate(W, 1.38, 2.35, -1)
plate(0, 0.82, 0.22, 1)

# ---------------------------------------------------------------- tavan
group("Tavan")
for x0, x1, z0, z1 in ((0, W, 0, L), (PX, W, L, ZD)):
    quad("tavan", (x0, H, z0), (x1, H, z0), (x1, H, z1), (x0, H, z1))
# pencere ustu kartonpiyer ve isik oyugu
box("tavan", (0, H - 0.20, 0.20), (W - 0.06, H - 0.11, 0.46))
box("isik_oyugu", (0, H - 0.11, 0.20), (W - 0.06, H, 0.37))

group("Lamba")
LX, LZ = 1.72, 1.75
cyl("metal", (LX, H, LZ), (LX, H - 0.035, LZ), 0.062, 0.05)
cyl("metal", (LX, H - 0.03, LZ), (LX, H - 0.17, LZ), 0.008)
cyl("beyaz_plastik", (LX, H - 0.15, LZ), (LX, H - 0.23, LZ), 0.018, 0.032)
sphere("ampul", (LX, H - 0.275, LZ), 0.045, 0.058, 0.045)

# ---------------------------------------------------------------- pencere ve perde
group("Pencere")
wx0, wx1, wy0, wy1 = 1.38, 2.52, 0.88, 2.30
box("cam", (wx0, wy0, 0.0), (wx1, wy1, 0.012))
for x in (wx0, wx0 + 0.55, wx1 - 0.05):
    box("pencere", (x, wy0, 0.0), (x + 0.05, wy1, 0.04))
for y in (wy0, wy1 - 0.06):
    box("pencere", (wx0, y, 0.0), (wx1, y + 0.06, 0.04))
box("tavan", (wx0 - 0.06, wy0 - 0.05, 0.0), (wx1 + 0.06, wy0, 0.07))
x = wx0 + 0.07
while x < wx1 - 0.08:
    box("stor", (x, wy0 + 0.05, 0.043), (x + 0.062, wy1 - 0.07, 0.047))
    x += 0.078

group("Perde")
u = np.linspace(0.30, W - 0.10, 420)
yy = np.linspace(0.025, H - 0.19, 14)
U, Y = np.meshgrid(u, yy)
fold = np.sin(U * 2 * math.pi / 0.115 + 1.3 * np.sin(U * 5.1)) * (0.030 - 0.014 * Y / H)
grid("tul", np.stack([U, Y, 0.135 + fold], -1))
box("beyaz_plastik", (0.28, H - 0.205, 0.09), (W - 0.08, H - 0.19, 0.19))

# ---------------------------------------------------------------- yatak
group("Yatak/baslik")
BZ0, BZ1 = 0.86, 2.48        # yatak genisligi
BX1 = 2.20                   # ayak ucu
n = 8
cw = (BZ1 - BZ0 + 0.12) / n
for i in range(n):
    z = BZ0 - 0.06 + i * cw
    t = (i + 0.5) / n * 2 - 1
    top = 1.17 - 0.09 * t * t
    rbox("kumas", (0.015, 0.08, z + 0.002), (0.14, top, z + cw - 0.002), 0.05, seg=3)
group("Yatak/govde")
rbox("kumas", (0.12, 0.10, BZ0), (BX1, 0.34, BZ1), 0.025)
for x in (0.22, BX1 - 0.12):
    for z in (BZ0 + 0.10, BZ1 - 0.10):
        cyl("mese", (x, 0, z), (x, 0.11, z), 0.022, 0.032)
rbox("carsaf", (0.14, 0.33, BZ0 + 0.03), (BX1 - 0.03, 0.54, BZ1 - 0.03), 0.06)


def quilt(x, z):
    a = np.abs(np.sin(math.pi * (x + 0.055 * np.sin(z * 2 * math.pi / 0.34)) / 0.30))
    b = np.abs(np.sin(math.pi * (z + 0.055 * np.sin(x * 2 * math.pi / 0.34)) / 0.30))
    return 0.048 * (np.minimum(a, b) ** 0.4) + 0.012 * np.sin(x * 3.1) * np.sin(z * 4.3)


rbox("yorgan", (0.22, 0.41, BZ0 - 0.035), (BX1 + 0.035, 0.57, BZ1 + 0.035), 0.075, puff=quilt)

# ---------------------------------------------------------------- komodinler


def nightstand(z0, z1, x0=0.03, x1=0.43):
    box("govde", (x0, 0.10, z0 + 0.015), (x1, 0.52, z1 - 0.015))
    box("mese", (x0 - 0.01, 0.52, z0), (x1 + 0.02, 0.55, z1))
    for x in (x0 + 0.03, x1 - 0.03):
        for z in (z0 + 0.045, z1 - 0.045):
            box("govde", (x - 0.022, 0, z - 0.022), (x + 0.022, 0.10, z + 0.022))
    for y0, y1 in ((0.13, 0.31), (0.33, 0.50)):
        box("govde", (x1, y0, z0 + 0.045), (x1 + 0.014, y1, z1 - 0.045))
        sphere("siyah", (x1 + 0.03, (y0 + y1) / 2, (z0 + z1) / 2), 0.018, 0.018, 0.018, 8)


group("Komodin_pencere")
nightstand(0.28, 0.76)
torus("beyaz_plastik", (0.30, 0.556, 0.55), 0.022, 0.005, normal_axis=1)

group("Komodin_giris")
nightstand(2.76, 3.26)
for _ in range(14):
    p = np.array((0.22, 0.575, 2.98)) + rng.normal(0, 1, 3) * (0.07, 0.008, 0.07)
    sphere("bez" if rng.random() < 0.7 else "yorgan", p, 0.07, 0.025 + rng.random() * 0.015, 0.055, 8)

# ---------------------------------------------------------------- sifonyer + ayna
group("Sifonyer/yuksek")
SB = L - 0.015
# yuksek kisim (aynanin altinda)
box("govde", (0.50, 0.12, SB - 0.40), (1.07, 0.80, SB))
box("mese", (0.485, 0.80, SB - 0.42), (1.085, 0.835, SB))
for x in (0.54, 1.03):
    for z in (SB - 0.36, SB - 0.04):
        box("govde", (x - 0.025, 0, z - 0.025), (x + 0.025, 0.12, z + 0.025))
for y in (0.15, 0.37, 0.58):
    box("govde", (0.53, y, SB - 0.414), (1.04, y + 0.19, SB - 0.40))
    sphere("siyah", (0.785, y + 0.095, SB - 0.43), 0.018, 0.018, 0.018, 8)
# pembe kutu ve altin cerceve
cyl("pembe", (0.93, 0.835, SB - 0.27), (0.93, 0.925, SB - 0.27), 0.065, 0.07, caps=True)
for dx, dz in ((-0.02, 0.01), (0.025, -0.015), (0.0, -0.01)):
    sphere("pembe", (0.93 + dx, 0.935, SB - 0.27 + dz), 0.022, 0.035, 0.022, 8)
torus("altin", (0.53, 0.915, SB - 0.30), 0.075, 0.007, normal_axis=0)
# alcak kisim
group("Sifonyer/alcak")
box("govde", (1.085, 0.12, SB - 0.43), (1.75, 0.66, SB))
box("mese", (1.085, 0.66, SB - 0.45), (1.77, 0.695, SB))
for x in (1.13, 1.71):
    for z in (SB - 0.36, SB - 0.04):
        box("govde", (x - 0.025, 0, z - 0.025), (x + 0.025, 0.12, z + 0.025))
box("govde", (1.12, 0.15, SB - 0.444), (1.71, 0.38, SB - 0.43))
sphere("siyah", (1.415, 0.265, SB - 0.46), 0.018, 0.018, 0.018, 8)
# acik cekmece (goruntuleyicide kapanabilir)
group("Sifonyer/cekmece")
dz0 = SB - 0.74
box("cekmece_ic", (1.13, 0.43, dz0), (1.70, 0.445, SB - 0.43))
box("cekmece_ic", (1.13, 0.445, dz0), (1.145, 0.59, SB - 0.43))
box("cekmece_ic", (1.685, 0.445, dz0), (1.70, 0.59, SB - 0.43))
box("govde", (1.11, 0.41, dz0 - 0.02), (1.72, 0.625, dz0))
sphere("siyah", (1.415, 0.52, dz0 - 0.035), 0.018, 0.018, 0.018, 8)
sphere("pembe", (1.46, 0.52, SB - 0.58), 0.14, 0.085, 0.11)
sphere("pembe", (1.35, 0.49, SB - 0.52), 0.09, 0.06, 0.08)
cyl("beyaz_plastik", (1.27, 0.445, SB - 0.64), (1.27, 0.60, SB - 0.64), 0.05)
cyl("pembe", (1.27, 0.60, SB - 0.64), (1.27, 0.603, SB - 0.64), 0.025)
group("Ayna")
MC = (0.88, 1.36, L - 0.025)
cyl("govde", (MC[0], MC[1], L), (MC[0], MC[1], L - 0.022), 0.33, n=64)
cyl("ayna", (MC[0], MC[1], L - 0.022), (MC[0], MC[1], L - 0.026), 0.30, n=64)
torus("govde", (MC[0], MC[1], L - 0.028), 0.318, 0.024)

# ---------------------------------------------------------------- besik
group("Besik")
CX0, CX1, CZ0, CZ1 = 1.74, 2.96, 0.19, 0.79
W_ = "besik_ahsap"
for x in (CX0, CX1 - 0.05):
    for z in (CZ0, CZ1 - 0.05):
        top = 0.98 if x > 2 else 0.90
        box(W_, (x, 0, z), (x + 0.05, top, z + 0.05))
        sphere(W_, (x + 0.025, top, z + 0.025), 0.03, 0.022, 0.03, 8)
for z in (CZ0 + 0.012, CZ1 - 0.038):
    rail_top = 0.74
    box(W_, (CX0 + 0.05, 0.30, z), (CX1 - 0.05, 0.345, z + 0.026))
    box(W_, (CX0 + 0.05, rail_top, z), (CX1 - 0.05, rail_top + 0.04, z + 0.026))
    for x in np.linspace(CX0 + 0.12, CX1 - 0.12, 12):
        cyl(W_, (x, 0.34, z + 0.013), (x, rail_top, z + 0.013), 0.011, n=10, caps=False)
    box(W_, (CX0 + 0.05, 0.12, z), (CX1 - 0.05, 0.26, z + 0.02))
# bas ve ayak tahtalari
for x, top, solid in ((CX0 + 0.012, 0.84, False), (CX1 - 0.042, 0.93, True)):
    box(W_, (x, 0.12, CZ0 + 0.05), (x + 0.03, 0.34, CZ1 - 0.05))
    zs = np.linspace(CZ0 + 0.05, CZ1 - 0.05, 17)
    for a, b in zip(zs[:-1], zs[1:]):
        t = ((a + b) / 2 - (CZ0 + CZ1) / 2) / ((CZ1 - CZ0) / 2)
        y = top + 0.045 * (1 - t * t)
        box(W_, (x, y - 0.05, a), (x + 0.03, y, b))
        if solid:
            box(W_, (x, 0.34, a), (x + 0.03, y - 0.05, b))
    if not solid:
        for z in np.linspace(CZ0 + 0.11, CZ1 - 0.11, 6):
            cyl(W_, (x + 0.015, 0.34, z), (x + 0.015, top - 0.02, z), 0.011, n=10, caps=False)
rbox("carsaf", (CX0 + 0.05, 0.34, CZ0 + 0.04), (CX1 - 0.05, 0.49, CZ1 - 0.04), 0.045)
rbox("yorgan", (CX0 + 0.06, 0.47, CZ0 + 0.045), (CX1 - 0.06, 0.52, CZ1 - 0.045), 0.024)
rbox("yorgan", (CX0 + 0.06, 0.50, CZ0 + 0.04), (CX1 - 0.07, 0.735, CZ0 + 0.085), 0.022)  # arka koruyucu
rbox("yorgan", (CX1 - 0.095, 0.50, CZ0 + 0.06), (CX1 - 0.048, 0.80, CZ1 - 0.06), 0.022)  # bas koruyucu

# ---------------------------------------------------------------- halilar
for i, (x0, x1, z0, z1, y) in enumerate(((0.55, 1.50, 1.75, 2.93, 0.010), (1.62, 2.55, 1.25, 3.18, 0.012),
                                         (0.55, 2.05, 0.36, 1.35, 0.008)), 1):
    group(f"Hali_{i}")
    rbox("hali", (x0, 0.001, z0), (x1, y, z1), 0.004)

# ---------------------------------------------------------------- kapi
group("Kapi")
for lo, hi in (((DX0 - 0.07, 0, ZD - 0.02), (DX0, DH + 0.07, ZD + 0.12)),
               ((DX1, 0, ZD - 0.02), (DX1 + 0.07, DH + 0.07, ZD + 0.12)),
               ((DX0, DH, ZD - 0.02), (DX1, DH + 0.07, ZD + 0.12))):
    box("kasa", lo, hi)
# kanat: mentese dogu tarafta, iceri dogru acik
hinge = np.array((DX1 - 0.005, 0.0, ZD - 0.025))
R = rot_y(math.radians(-80))
dw = DX1 - DX0 - 0.012


def leaf(m, u0, u1, y0, y1, t0, t1):
    box(m, (hinge[0] - u1, y0, hinge[2] + t0), (hinge[0] - u0, y1, hinge[2] + t1), R=R, pivot=hinge)


leaf("kapi", 0, dw, 0.012, DH - 0.008, -0.04, 0)
for t0, t1 in ((-0.043, -0.04), (0, 0.003)):
    for u in (0.12, 0.145, dw - 0.14, dw - 0.115):
        leaf("kasa", u, u + 0.006, 0.16, DH - 0.16, t0, t1)
for t0, t1, a, b in ((-0.095, -0.04, -0.095, -0.075), (0.0, 0.055, 0.035, 0.055)):
    leaf("metal", dw - 0.085, dw - 0.055, 1.005, 1.035, t0, t1)
    leaf("metal", dw - 0.19, dw - 0.055, 1.008, 1.032, a, b)

# ---------------------------------------------------------------- GLB yaz
buf = bytearray()
views, accessors, meshes, nodes = [], [], [], []


def view(data, target=None):
    while len(buf) % 4:
        buf.append(0)
    v = {"buffer": 0, "byteOffset": len(buf), "byteLength": len(data)}
    if target:
        v["target"] = target
    buf.extend(data)
    views.append(v)
    return len(views) - 1


def accessor(a, ctype, kind, target, minmax=False):
    acc = {"bufferView": view(a.tobytes(), target), "componentType": ctype, "count": len(a), "type": kind}
    if minmax:
        acc["min"], acc["max"] = a.min(0).tolist(), a.max(0).tolist()
    accessors.append(acc)
    return len(accessors) - 1


roots, parents = [], {}
for gname, parts in groups.items():
    prims = []
    for mname, g in parts.items():
        prims.append({"attributes": {
            "POSITION": accessor(np.concatenate(g["p"]), 5126, "VEC3", 34962, True),
            "NORMAL": accessor(np.concatenate(g["n"]), 5126, "VEC3", 34962),
            "TEXCOORD_0": accessor(np.concatenate(g["t"]), 5126, "VEC2", 34962)},
            "indices": accessor(np.concatenate(g["i"]), 5125, "SCALAR", 34963),
            "material": mat_index[mname]})
    name = gname.replace("/", "_")
    meshes.append({"name": name, "primitives": prims})
    nodes.append({"name": name, "mesh": len(meshes) - 1})
    idx = len(nodes) - 1
    if "/" in gname:
        top = gname.split("/")[0]
        if top not in parents:
            nodes.append({"name": top, "children": []})
            parents[top] = len(nodes) - 1
            roots.append(parents[top])
        nodes[parents[top]]["children"].append(idx)
    else:
        roots.append(idx)
images = [{"bufferView": view(t), "mimeType": "image/png"} for t in textures]
while len(buf) % 4:
    buf.append(0)
gltf = {"asset": {"version": "2.0", "generator": "oda-modeli"}, "scene": 0,
        "scenes": [{"name": "Yatak odasi", "nodes": roots}],
        "nodes": nodes, "meshes": meshes, "materials": materials,
        "textures": [{"source": i, "sampler": 0} for i in range(len(images))],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "images": images, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(buf)}]}
js = json.dumps(gltf, separators=(",", ":")).encode()
js += b" " * (-len(js) % 4)
glb = (struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(buf)) + struct.pack("<I4s", len(js), b"JSON") + js
       + struct.pack("<I4s", len(buf), b"BIN\0") + bytes(buf))
open(os.path.join(HERE, "oda.glb"), "wb").write(glb)

tpl = open(os.path.join(HERE, "viewer.html"), encoding="utf-8").read()
# tasinabilir esyalar: (kimlik, ad, tur, [x olcusunun adi, z olcusunun adi])
ITEMS = [("Yatak", "Yatak", "floor", ["Boy", "En"]),
         ("Besik", "Beşik", "floor", ["En", "Derinlik"]),
         ("Sifonyer", "Şifonyer", "floor", ["En", "Derinlik"]),
         ("Komodin_pencere", "Komodin (pencere yanı)", "floor", ["Derinlik", "En"]),
         ("Komodin_giris", "Komodin (şifonyer yanı)", "floor", ["Derinlik", "En"]),
         ("Ayna", "Ayna", "wall", ["Çap", None]),
         ("Hali_1", "Halı 1", "rug", ["En", "Boy"]),
         ("Hali_2", "Halı 2", "rug", ["En", "Boy"]),
         ("Hali_3", "Halı 3", "rug", ["En", "Boy"])]


def bounds(key):
    p = np.concatenate([a for g in groups[key].values() for a in g["p"]])
    lo, hi = p.min(0), p.max(0)
    return [round(float(v), 4) for v in (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])]


items = [{"id": i, "name": n, "type": t, "dims": d,
          "parts": [{"key": k.replace("/", "_"), "box": bounds(k)} for k in groups if k == i or k.startswith(i + "/")]}
         for i, n, t, d in ITEMS]
cfg = {"W": W, "L": L, "H": H, "PW": PW, "PL": PL, "lamp": [LX, H - 0.30, LZ], "items": items,
       "drawerShift": 0.31,
       "column": [W - 0.26, W, 0.82, 1.27], "curtain": [0.28, W - 0.08, 0.0, 0.175],
       "door": {"x": float(hinge[0]), "z": float(hinge[2]), "r": round(dw + 0.012, 3)}}
html = tpl.replace("__CFG__", json.dumps(cfg)).replace("__GLB__", base64.b64encode(glb).decode())
open(os.path.join(HERE, "oda.html"), "w", encoding="utf-8").write(html)
print(f"oda.glb {len(glb) / 1e6:.1f} MB, {sum(a['count'] for a in accessors if a['type'] == 'SCALAR') // 3} ucgen")
