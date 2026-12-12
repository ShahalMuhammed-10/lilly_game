
# from django.core.serializers import python


# lilyum.py - a lily that grows and blooms, drawn as thousands of glowing particles.

# Install:  python -m pip install pygame-ce numpy
# Run:      python lilyum.py
# Keys:     R = restart, ESC = quit
# Extra:    python lilyum.py --shot 9.0 out.png   (render one frame, no window)
import math
import os
import sys

import numpy as np

if "--shot" in sys.argv:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

# ----------------------------------------------------------------- settings
W, H = 720, 900          # window size
FPS = 60
LOOP = 18.0              # seconds before the animation restarts
TILT = 0.5               # how far we look down on the flower (radians)
TC, TS = math.cos(TILT), math.sin(TILT)
GAIN = 2.6               # overall brightness
rng = np.random.default_rng(7)


# ----------------------------------------------------------------- helpers
def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def midrib(L, a0, curl, K=40):
    """Centre line of a petal/leaf. Angle (from vertical) = a0 + curl*u^1.6.
    Returns u, r (distance outward), h (height)."""
    us = np.linspace(0, 1, K + 1)
    al = a0 + curl * us ** 1.6
    ds = L / K
    r = np.concatenate([[0], np.cumsum(np.sin(al[1:]) * ds)])
    h = np.concatenate([[0], np.cumsum(np.cos(al[1:]) * ds)])
    return us, r, h


def sampler(profile, n, count):
    """Sample u in [0,1] with density proportional to the width profile,
    so particles spread evenly over the area of the shape."""
    ug = np.linspace(0, 1, 400)
    cdf = np.cumsum(profile(ug))
    cdf = cdf / cdf[-1] + np.linspace(0, 1e-9, 400)
    return np.interp(rng.random(count), cdf, ug)


def petal_profile(u):
    return np.sin(np.pi * np.clip(u, 0, 1)  0.75)  0.8


def leaf_profile(u):
    return np.sin(np.pi * np.clip(u, 0, 1)  0.6)  0.9


def mix(c1, c2, t):
    c1 = np.asarray(c1, np.float32)
    c2 = np.asarray(c2, np.float32)
    return c1 + (c2 - c1) * np.asarray(t, np.float32)[:, None]


# ----------------------------------------------------------------- scene data
GX, GY, HS = W / 2, H * 0.93, 400.0      # stem base x, base y, stem height
BEND, SWAY = -28.0, 10.0


def stem_x(s, t):
    return GX + BEND * np.sin(s * 2.2) + SWAY * s ** 2 * np.sin(t * 0.8)


def stem_y(s):
    return GY - HS * s


# --- stem particles
NS = 1600
st_s = rng.random(NS)
st_dx = rng.normal(0, 1, NS)
st_dy = rng.normal(0, 1, NS)
st_col = mix((40, 120, 55), (130, 200, 95), rng.random(NS) ** 1.5)

# --- petals: 3 outer + 3 inner
NP = 4200
petals = []
for k in range(6):
    outer = (k % 2 == 0)
    u = sampler(petal_profile, 400, NP)
    v = rng.uniform(-1, 1, NP)
    av = np.abs(v)

    col = mix((238, 248, 215), (255, 236, 242), smooth(u * 2.2))
    pink = (av ** 2 * 0.6 * smooth(u * 1.5)) + smooth((u - 0.75) * 4) * 0.25
    col = col + (np.array((255, 140, 190), np.float32) - col) * pink[:, None]
    stripe = (u < 0.35) & (av < 0.18)                      # yellow throat
    col[stripe] = (255, 214, 90)
    spots = (u > 0.12) & (u < 0.55) & (rng.random(NP) < 0.08 * (1 - av))
    col[spots] = (190, 35, 105)                             # freckles
    vein = av < 0.05
    col[vein] = col[vein] * 0.85 + np.array((255, 255, 255)) * 0.15

    petals.append(dict(
        phi=k * math.pi / 3,
        L=235.0 if outer else 215.0,
        Wp=0.30 if outer else 0.36,
        a_closed=0.45, c_closed=-0.8,
        a_open=0.50 if outer else 0.34,
        c_open=1.55 if outer else 1.15,
        u=u, v=v, col=col.astype(np.float32),
    ))

# --- leaves
NL = 1800
leaves = []
for s0, side, Lm in ((0.14, 1, 190), (0.30, -1, 170), (0.46, 1, 140), (0.60, -1, 115)):
    u = sampler(leaf_profile, 400, NL)
    v = rng.uniform(-1, 1, NL)
    col = mix((30, 105, 50), (120, 205, 100), np.clip(0.35 + 0.35 * v + 0.3 * u, 0, 1))
    col[np.abs(v) < 0.05] = (175, 235, 140)                 # midrib
    leaves.append(dict(s0=s0, side=side, L=Lm, u=u, v=v, col=col.astype(np.float32)))
[12/12/2026 11:31 AM] MCcaliStr: # --- stamens (6) + pistil (1)
stamens = []
for k in range(6):
    stamens.append(dict(phi=k * math.pi / 3 + 0.3,
                        u=rng.random(120),
                        blob=rng.normal(0, 1, (45, 3))))
pistil = dict(u=rng.random(150), blob=rng.normal(0, 1, (50, 3)))

# --- floating sparks
NF = 70
fx0 = rng.random(NF) * W
fy0 = rng.random(NF) * H
fvy = -rng.uniform(12, 35, NF)
fph = rng.random(NF) * 6.28
fph2 = rng.random(NF) * 6.28


# ----------------------------------------------------------------- drawing
def project(X, Y, Z, ox, oy, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    Xr = X * c - Y * s
    Yr = X * s + Y * c
    return ox + Xr, oy - (Z * TC + Yr * TS), Yr


def render(t, buf):
    """Draw everything at time t (seconds) into buf (3, W*H) as additive light."""
    buf.fill(0)
    xs, ys, cs, al = [], [], [], []

    def add(x, y, col, a):
        n = len(x)
        xs.append(np.asarray(x, np.float32))
        ys.append(np.asarray(y, np.float32))
        cs.append(np.broadcast_to(np.asarray(col, np.float32), (n, 3)))
        al.append(np.broadcast_to(np.asarray(a, np.float32), (n,)))

    grow = float(smooth(t / 4.0))                  # stem height 0..1
    bud = float(smooth((t - 2.6) / 2.2))           # bud size 0..1
    g = float(smooth((t - 5.0) / 7.0))             # bloom 0..1
    yaw = 0.06 * t

    # ---- stem
    m = st_s <= grow
    if m.any():
        s = st_s[m]
        wd = lerp(5.0, 2.6, s)
        add(stem_x(s, t) + st_dx[m] * wd * 0.55,
            stem_y(s) + st_dy[m] * 0.8, st_col[m], 0.6)

    # ---- leaves
    for lf in leaves:
        lg = float(smooth(np.clip((grow - lf["s0"]) * 2.5, 0, 1)))
        if lg <= 0.01:
            continue
        L = lf["L"] * lg
        a0 = lerp(0.10, 0.75, lg)
        curl = lerp(0.0, 0.7, lg)
        us, r, h = midrib(L, a0, curl)
        u, v = lf["u"], lf["v"]
        rr, hh = np.interp(u, us, r), np.interp(u, us, h)
        ang = a0 + curl * u ** 1.6
        w = leaf_profile(u) * 0.16 * L
        pr = rr + np.cos(ang) * w * v
        ph = hh - np.sin(ang) * w * v
        ax, ay = stem_x(lf["s0"], t), stem_y(lf["s0"])
        add(ax + lf["side"] * pr, ay - ph, lf["col"], 0.55)

    # ---- flower
    if bud > 0.01:
        s_top = grow
        ox, oy = float(stem_x(s_top, t)), float(stem_y(s_top))
        Lp = 0.08 + 0.92 * bud

        for p in petals:
            L = p["L"] * Lp
            a0 = lerp(p["a_closed"], p["a_open"], g)
            curl = lerp(p["c_closed"], p["c_open"], g)
            us, r, h = midrib(L, a0, curl)
            u, v = p["u"], p["v"]
            rr, hh = np.interp(u, us, r), np.interp(u, us, h)
            w = petal_profile(u) * p["Wp"] * L
            dphi = np.clip(v * w / np.maximum(rr, 0.12 * L), -0.95, 0.95)
            ph = p["phi"] + dphi
            X, Y = rr * np.cos(ph), rr * np.sin(ph)
            x, y, depth = project(X, Y, hh, ox, oy, yaw)
            shade = np.clip(1.0 - 0.30 * depth / (0.8 * L + 1), 0.55, 1.15)

            col = p["col"]
            green = (1 - g) * smooth((u - 0.5) * 2) * 0.8     # green-tipped bud
            col = col + (np.array((170, 210, 120), np.float32) - col) * green[:, None]
            add(x, y, col * shade[:, None], 0.32)

        # stamens + pistil appear as the flower opens
        vis = float(smooth(g * 3))
        if vis > 0.01:
            Ls = 0.62 * 235 * Lp
            for sd in stamens:
                us, r, h = midrib(Ls, lerp(0.05, 0.35, g), lerp(0.0, 0.9, g))
                u = sd["u"]
                rr, hh = np.interp(u, us, r), np.interp(u, us, h)
                x, y, _ = project(rr * math.cos(sd["phi"]), rr * math.sin(sd["phi"]),
                                  hh, ox, oy, yaw)
                add(x, y, (235, 240, 200), 0.5 * vis)
                ex = r[-1] * math.cos(sd["phi"]) + sd["blob"][:, 0] * 3
                ey = r[-1] * math.sin(sd["phi"]) + sd["blob"][:, 1] * 3
                ez = h[-1] + sd["blob"][:, 2] * 2
                x, y, _ = project(ex, ey, ez, ox, oy, yaw)
                add(x, y, (255, 150, 30), 0.9 * vis)
[12/12/2026 11:31 AM] MCcaliStr: Lpis = 0.75 * 235 * Lp
            us, r, h = midrib(Lpis, 0.05, lerp(0.0, 0.5, g))
            u = pistil["u"]
            rr, hh = np.interp(u, us, r), np.interp(u, us, h)
            x, y, _ = project(rr, 0 * rr, hh, ox, oy, yaw)
            add(x, y, (210, 245, 190), 0.6 * vis)
            b = pistil["blob"]
            x, y, _ = project(r[-1] + b[:, 0] * 3, b[:, 1] * 3, h[-1] + b[:, 2] * 3,
                              ox, oy, yaw)
            add(x, y, (255, 120, 170), 0.9 * vis)

    # ---- sparks
    sy = (fy0 + fvy * t) % H
    sx = fx0 + 18 * np.sin(t * 0.6 + fph)
    tw = 0.3 + 0.7 * np.sin(t * 1.5 + fph2) ** 2
    add(sx, sy, (255, 220, 150), tw * (0.25 + 0.75 * g) * 0.9)

    # ---- splat all points at once (bilinear, additive)
    x = np.concatenate(xs)
    y = np.concatenate(ys)
    c = np.concatenate(cs)
    a = np.concatenate(al)
    fx, fy = np.floor(x), np.floor(y)
    dx, dy = x - fx, y - fy
    fx, fy = fx.astype(np.int32), fy.astype(np.int32)
    idx_l, w_l, col_l = [], [], []
    for ox_, oy_, wt in ((0, 0, (1 - dx) * (1 - dy)), (1, 0, dx * (1 - dy)),
                         (0, 1, (1 - dx) * dy), (1, 1, dx * dy)):
        px, py = fx + ox_, fy + oy_
        ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
        idx_l.append(px[ok] * H + py[ok])
        w_l.append((wt * a)[ok])
        col_l.append(c[ok])
    idx = np.concatenate(idx_l)
    wgt = np.concatenate(w_l)
    col = np.concatenate(col_l)
    for ch in range(3):
        buf[ch] += np.bincount(idx, weights=col[:, ch] * wgt, minlength=W * H)


def tonemap(buf, fade):
    v = 255.0 * (1.0 - np.exp(-buf * (GAIN * fade / 255.0)))
    img = np.stack([v[0].reshape(W, H), v[1].reshape(W, H), v[2].reshape(W, H)], axis=-1)
    return img.astype(np.uint8)


def make_bg():
    y = np.linspace(0, 1, H)[None, :, None]
    x = np.linspace(-1, 1, W)[:, None, None]
    top, bot = np.array((8, 6, 20)), np.array((26, 12, 40))
    img = top + (bot - top) * y
    vignette = 1.0 - 0.35 * (x ** 2)
    img = img * vignette
    gy = np.exp(-((y - 0.93) / 0.05)  2) * np.exp(-(x / 0.55)  2)   # ground glow
    img = img + gy * np.array((30, 40, 25))
    img = np.broadcast_to(img, (W, H, 3)).copy()
    for _ in range(90):                                                  # stars
        sx, sy = rng.integers(0, W), rng.integers(0, int(H * 0.8))
        img[sx, sy] += rng.integers(40, 120)
    return pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8))


def compose(screen, bg, buf, t):
    fade = float(smooth(t / 0.6) * (1 - smooth((t - LOOP + 1.5) / 1.5)))
    render(t, buf)
    surf = pygame.surfarray.make_surface(tonemap(buf, fade))
    screen.blit(bg, (0, 0))
    screen.blit(surf, (0, 0), special_flags=pygame.BLEND_ADD)
    small = pygame.transform.smoothscale(surf, (W // 5, H // 5))
    big = pygame.transform.smoothscale(small, (W, H))
    big.fill((120, 120, 120), special_flags=pygame.BLEND_MULT)
    screen.blit(big, (0, 0), special_flags=pygame.BLEND_ADD)


# ----------------------------------------------------------------- main
def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Lilyum")
    bg = make_bg()
    buf = np.zeros((3, W * H), np.float32)

    if "--shot" in sys.argv:
        i = sys.argv.index("--shot")
        compose(screen, bg, buf, float(sys.argv[i + 1]))
        pygame.image.save(screen, sys.argv[i + 2])
        return

    clock = pygame.time.Clock()
    t = 0.0
    while True:
        dt = clock.tick(FPS) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN and e.key == pygame.K_r:
                t = 0.0
        t = (t + dt) % LOOP
        compose(screen, bg, buf, t)
        pygame.display.flip()


if name == "main":
    main()