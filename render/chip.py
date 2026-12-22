# builds the ph-1 chip and renders the frames the home page scrubs through while scrolling
# run: blender -b -P render/chip.py -- --out DIR [--portrait] [--frames 0,10,20 | --range 0 420] [--scale 100] [--samples 128]
import argparse
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--portrait", action="store_true")
ap.add_argument("--frames", default="")
ap.add_argument("--range", nargs=2, type=int)
ap.add_argument("--scale", type=int, default=100)
ap.add_argument("--samples", type=int, default=128)
args = ap.parse_args(argv)

rng = random.Random(6)

# the shot list, in frames. the page's script uses the same numbers
INTRO_END = 50        # light finds the closed chip, played once on load
LID_END = 110         # the lid lifts away
LAYERS_END = 200      # three metal layers float up
TOUR_START = 235      # the camera arrives at the first block
STOP = 40             # frames from one block to the next
TOUR_END = TOUR_START + STOP * 6
LAST = TOUR_END + 45  # pulled back over the whole die

# block name, centre x, centre y, width, height, in tour order
BLOCKS = [
    ("home", -2.60, 2.20, 3.2, 4.0),
    ("letters", 0.50, 2.20, 2.4, 4.0),
    ("compiler", 3.10, 2.20, 2.2, 4.0),
    ("lab", 2.90, -1.50, 2.6, 2.6),
    ("atlas", -0.20, -2.20, 3.0, 4.0),
    ("display", -3.10, -2.20, 2.2, 4.0),
]


# ---------- materials ----------

def principled(name, color, metallic, rough, vary=0.0, vary_scale=3.0, bump=0.0, bump_scale=200.0, stretch=None):
    """a principled material whose roughness drifts a little, so no surface looks computer-perfect"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if vary or bump:
        pos = nt.nodes.new("ShaderNodeNewGeometry")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = stretch or (1, 1, 1)
        nt.links.new(pos.outputs["Position"], mapping.inputs["Vector"])
    if vary:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = vary_scale
        n.inputs["Detail"].default_value = 6
        r = nt.nodes.new("ShaderNodeMapRange")
        r.inputs["From Min"].default_value = 0.3
        r.inputs["From Max"].default_value = 0.7
        r.inputs["To Min"].default_value = max(0.02, rough - vary)
        r.inputs["To Max"].default_value = rough + vary
        nt.links.new(mapping.outputs["Vector"], n.inputs["Vector"])
        nt.links.new(n.outputs[0], r.inputs["Value"])
        nt.links.new(r.outputs["Result"], b.inputs["Roughness"])
    if bump:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = bump_scale
        n.inputs["Detail"].default_value = 3
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.01
        nt.links.new(mapping.outputs["Vector"], n.inputs["Vector"])
        nt.links.new(n.outputs[0], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def glow(name):
    """a gold line that can light up. its strength is set per frame"""
    m = principled(name, (0.9, 0.56, 0.2), 1.0, 0.3)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (1.0, 0.56, 0.12, 1)
    b.inputs["Emission Strength"].default_value = 0
    return m


def pulse_material():
    """bus lines with a bright packet travelling along them, placed by the vertex attribute 't'"""
    m = principled("pulse", (0.95, 0.62, 0.24), 1.0, 0.25)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (1.0, 0.58, 0.14, 1)
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "t"
    head = nt.nodes.new("ShaderNodeValue")
    head.name = "head"
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    nt.links.new(at.outputs["Fac"], sub.inputs[0])
    nt.links.new(head.outputs[0], sub.inputs[1])
    ab = nt.nodes.new("ShaderNodeMath")
    ab.operation = "ABSOLUTE"
    nt.links.new(sub.outputs[0], ab.inputs[0])
    r = nt.nodes.new("ShaderNodeMapRange")
    r.interpolation_type = "SMOOTHERSTEP"
    r.inputs["From Min"].default_value = 0.0
    r.inputs["From Max"].default_value = 0.35
    r.inputs["To Min"].default_value = 6.0
    r.inputs["To Max"].default_value = 0.0
    nt.links.new(ab.outputs[0], r.inputs["Value"])
    nt.links.new(r.outputs["Result"], b.inputs["Emission Strength"])
    return m


# ---------- geometry ----------

def add_mesh(name, verts, faces, mat, parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def boxes(name, items, mat, parent=None, chamfer=0.18, attr=None):
    """many boxes in one mesh. each item is x0, y0, x1, y1, z0, z1
    the top edges are chamfered so they catch the light the way etched metal does"""
    if not items:
        return None
    a = np.array(items, dtype=np.float64)
    x0, y0, x1, y1, z0, z1 = a.T
    c = np.minimum.reduce([x1 - x0, y1 - y0, (z1 - z0) * 2]) * chamfer
    n = len(a)
    v = np.empty((n, 12, 3))
    rings = [(0, z0), (0, z1 - c), (1, z1)]
    for r, (inset, z) in enumerate(rings):
        k = c * inset
        for q, (x, y) in enumerate([(x0 + k, y0 + k), (x1 - k, y0 + k), (x1 - k, y1 - k), (x0 + k, y1 - k)]):
            v[:, r * 4 + q, 0], v[:, r * 4 + q, 1], v[:, r * 4 + q, 2] = x, y, z
    f = [(8, 9, 10, 11)]
    for r in (0, 4):
        f += [(r + q, r + (q + 1) % 4, r + 4 + (q + 1) % 4, r + 4 + q) for q in range(4)]
    f = np.array(f)
    faces = (f[None] + (np.arange(n) * 12)[:, None, None]).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n * 12)
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel().astype(np.int32))
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.shade_flat()
    if attr is not None:
        at = me.attributes.new("t", "FLOAT", "POINT")
        at.data.foreach_set("value", np.asarray(attr, dtype=np.float32).ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def slab(name, sx, sy, z0, z1, mat, bevel=0.05, corner=0.0, parent=None):
    """a solid plate with softened edges, and rounded corners when corner is set"""
    pts = []
    if corner:
        for cx, cy, a0 in [(1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)]:
            for s in range(9):
                a = math.radians(a0 + s * 90 / 8)
                pts.append((cx * (sx / 2 - corner) + corner * math.cos(a), cy * (sy / 2 - corner) + corner * math.sin(a)))
    else:
        pts = [(sx / 2, sy / 2), (-sx / 2, sy / 2), (-sx / 2, -sy / 2), (sx / 2, -sy / 2)]
    n = len(pts)
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    ob = add_mesh(name, verts, faces, mat, parent)
    if bevel:
        m = ob.modifiers.new("bevel", "BEVEL")
        m.width = bevel
        m.segments = 4
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(40)
        m.harden_normals = True
        ob.data.shade_smooth()
    return ob


def cut(ob, cutter):
    """boolean the cutter out of ob before its bevel runs"""
    m = ob.modifiers.new("cut", "BOOLEAN")
    m.object = cutter
    m.operation = "DIFFERENCE"
    m.solver = "EXACT"
    with bpy.context.temp_override(object=ob, active_object=ob):
        bpy.ops.object.modifier_move_to_index(modifier="cut", index=0)
    cutter.hide_render = True
    cutter.hide_viewport = True


# ---------- the circuits, one shape for each project ----------

Z = 0.0  # top of the silicon


def fill_cells(rect, out, pitch=0.09, density=0.75, h=(0.012, 0.03)):
    """rows of small standard cells, the texture between the bigger shapes"""
    x0, y0, x1, y1 = rect
    y = y0
    while y + pitch * 0.7 < y1:
        x = x0
        while x < x1:
            w = pitch * rng.choice([0.5, 0.8, 1.2, 2.0])
            if x + w > x1:
                break
            if rng.random() < density:
                out.append((x, y, x + w * 0.86, y + pitch * 0.7, Z, Z + rng.uniform(*h)))
            x += w
        y += pitch


def block_home(b, gold, dark, lit):
    # a neighbourhood: streets, lots, and houses of different heights with a few lights on
    _, cx, cy, w, h = b
    x0, y0 = cx - w / 2, cy - h / 2
    nx, ny = 6, 8
    sx, sy = w / nx, h / ny
    for i in range(nx):
        for j in range(ny):
            lx, ly = x0 + i * sx + 0.05, y0 + j * sy + 0.05
            lw, lh = sx - 0.10, sy - 0.10
            dark.append((lx, ly, lx + lw, ly + lh, Z, Z + 0.02))
            split = rng.random() < 0.6
            for part in range(2 if split else 1):
                pw = lw / (2 if split else 1)
                m = 0.035
                hx, hy = lx + part * pw + m, ly + m
                hw, hh = pw - 2 * m, lh - 2 * m
                tall = rng.choice([0.07, 0.10, 0.14, 0.2, 0.28])
                gold.append((hx, hy, hx + hw, hy + hh, Z + 0.02, Z + tall))
                gold.append((hx + hw * 0.2, hy + hh * 0.2, hx + hw * 0.6, hy + hh * 0.65, Z + tall, Z + tall + 0.03))
                if rng.random() < 0.5:
                    lit.append((hx - 0.014, hy + hh * 0.2, hx + 0.004, hy + hh * 0.8, Z + 0.03, Z + tall * 0.75))
    for i in range(1, nx):
        lit.append((x0 + i * sx - 0.007, y0, x0 + i * sx + 0.007, y0 + h, Z, Z + 0.012))
    for j in range(1, ny, 2):
        lit.append((x0, y0 + j * sy - 0.007, x0 + w, y0 + j * sy + 0.007, Z, Z + 0.012))


def block_letters(b, gold, dark, lit):
    # a page: a heading, then paragraphs of words set in lines
    _, cx, cy, w, h = b
    x0, x1, y1 = cx - w / 2 + 0.12, cx + w / 2 - 0.12, cy + h / 2 - 0.14
    dark.append((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, Z, Z + 0.012))
    gold.append((x0, y1 - 0.24, x0 + w * 0.62, y1, Z, Z + 0.15))
    y = y1 - 0.40
    line = 0
    while y > cy - h / 2 + 0.1:
        last = line % 7 == 6
        end = x0 + (x1 - x0) * (rng.uniform(0.35, 0.7) if last else 1)
        x = x0
        while x < end - 0.05:
            ww = min(rng.uniform(0.08, 0.34), end - x)
            is_lit = rng.random() < 0.13
            (lit if is_lit else gold).append((x, y - 0.062, x + ww, y, Z + 0.012, Z + (0.055 if is_lit else rng.uniform(0.05, 0.085))))
            x += ww + 0.04
        y -= 0.20 if last else 0.108
        line += 1


def block_compiler(b, gold, dark, lit):
    # a syntax tree, drawn as the h-tree a real chip uses to spread its clock
    _, cx, cy, w, h = b
    fill_cells((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), dark, pitch=0.06, density=0.55, h=(0.008, 0.016))

    def branch(x, y, dx, dy, depth, width):
        z1 = Z + 0.06 + depth * 0.045
        (lit if depth % 2 else gold).append((x - dx - width / 2, y - width / 2, x + dx + width / 2, y + width / 2, Z + 0.03, z1))
        for sx in (-1, 1):
            gold.append((x + sx * dx - width / 2, y - dy - width / 2, x + sx * dx + width / 2, y + dy + width / 2, Z + 0.03, z1 + 0.004))
            for sy in (-1, 1):
                px, py = x + sx * dx, y + sy * dy
                if depth:
                    branch(px, py, dx / 2, dy / 2, depth - 1, width * 0.68)
                else:
                    r = 0.075
                    gold.append((px - r, py - r, px + r, py + r, Z + 0.03, Z + 0.13))

    branch(cx, cy, w / 4, h / 4, 2, 0.12)
    r = 0.15
    gold.append((cx - r, cy - r, cx + r, cy + r, Z + 0.03, Z + 0.24))
    lit.append((cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55, Z + 0.24, Z + 0.252))


def block_lab(b, gold, dark, lit):
    # an 8 by 8 board, each square as tall as the value the network gives it
    _, cx, cy, w, h = b
    s = w / 8
    for i in range(8):
        for j in range(8):
            x, y = cx - w / 2 + i * s, cy - h / 2 + j * s
            d = math.hypot(i - 3.5, j - 3.5)
            if (i + j) % 2:
                tall = 0.05 + 0.20 * math.exp(-(d / 2.4) ** 2) + rng.uniform(0, 0.05)
                gold.append((x + 0.022, y + 0.022, x + s - 0.022, y + s - 0.022, Z, Z + tall))
            else:
                dark.append((x + 0.022, y + 0.022, x + s - 0.022, y + s - 0.022, Z, Z + 0.03))
                n = 4
                for q in range(n * n):
                    qx, qy = x + 0.05 + (q % n) * (s - 0.1) / n, y + 0.05 + (q // n) * (s - 0.1) / n
                    target = lit if rng.random() < 0.28 else gold
                    target.append((qx, qy, qx + 0.034, qy + 0.034, Z + 0.03, Z + 0.055))


def block_atlas(b, gold, dark, lit):
    # shelves of posters, laid out like banks of memory
    _, cx, cy, w, h = b
    x0, y0 = cx - w / 2, cy - h / 2
    rows, cols = 6, 9
    sy, sx = h / rows, w / cols
    for r in range(rows):
        gold.append((x0, y0 + r * sy + 0.02, x0 + w, y0 + r * sy + 0.06, Z, Z + 0.12))
        lit.append((x0, y0 + r * sy + 0.072, x0 + w, y0 + r * sy + 0.086, Z, Z + 0.03))
        for c in range(cols):
            px, py = x0 + c * sx + 0.03, y0 + r * sy + 0.11
            pw, ph = sx - 0.06, sy - 0.15
            lift = rng.choice([0.05, 0.06, 0.08, 0.13])
            dark.append((px, py, px + pw, py + ph, Z, Z + lift))
            k = 6
            on = rng.random() < 0.22
            for q in range(k):
                qy = py + 0.03 + q * (ph - 0.06) / k
                (lit if on and q % 2 else gold).append((px + 0.02, qy, px + pw - 0.02, qy + (ph - 0.06) / k * 0.55, Z + lift, Z + lift + 0.016))


def block_display(b, gold, dark, lit):
    # two screens and the wide bus that moves windows between them
    _, cx, cy, w, h = b
    fill_cells((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), dark, pitch=0.08, density=0.7)
    for sy, sh in ((1.02, 1.55), (-1.12, 1.3)):
        y0, y1 = cy + sy - sh / 2, cy + sy + sh / 2
        x0, x1 = cx - w / 2 + 0.1, cx + w / 2 - 0.1
        for q in range(5):
            m = q * 0.075
            t = 0.036
            z1 = Z + 0.17 - q * 0.02
            target = lit if q == 3 else gold
            target += [
                (x0 + m, y0 + m, x1 - m, y0 + m + t, Z + 0.02, z1), (x0 + m, y1 - m - t, x1 - m, y1 - m, Z + 0.02, z1),
                (x0 + m, y0 + m + t, x0 + m + t, y1 - m - t, Z + 0.02, z1), (x1 - m - t, y0 + m + t, x1 - m, y1 - m - t, Z + 0.02, z1),
            ]
        gold.append((x0 + 0.45, y0 + 0.45, x1 - 0.45, y1 - 0.45, Z + 0.02, Z + 0.06))
    for q in range(12):
        x = cx - 0.55 + q * 0.1
        (lit if q % 3 == 0 else gold).append((x, cy - 0.5, x + 0.05, cy + 0.28, Z + 0.03, Z + 0.09))


def hokie_bird(gold, dark, lit):
    # chip designers hide small drawings in the corners of their dies. this one is a pixel hokie bird
    art = [
        "....##..##....",
        "...########...",
        "..##########..",
        ".############.",
        ".##oo####oo##.",
        ".##oo####oo##.",
        ".############.",
        "..==========..",
        "..==========..",
        ".############.",
        ".############.",
        "..##########..",
        "...##....##...",
        "..===....===..",
    ]
    s = 0.066
    ox, oy = 3.42, -3.12
    for r, row in enumerate(art):
        for c, ch in enumerate(row):
            x, y = ox + (c - 7) * s, oy - r * s
            box = (x + 0.004, y + 0.004, x + s - 0.004, y + s - 0.004)
            if ch == "#":
                gold.append((*box, Z, Z + 0.05))
            elif ch == "=":
                lit.append((*box, Z, Z + 0.075))
            elif ch == "o":
                dark.append((*box, Z, Z + 0.02))


# ---------- scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

GOLD = principled("gold", (1.0, 0.66, 0.27), 1.0, 0.2, vary=0.04, vary_scale=11)
GOLD_FINE = principled("gold_fine", (0.98, 0.62, 0.24), 1.0, 0.23, vary=0.025, vary_scale=4)
LID = principled("lid", (1.0, 0.67, 0.29), 1.0, 0.25, vary=0.05, vary_scale=2.0, bump=0.05, bump_scale=30, stretch=(0.25, 60, 1))
INK = principled("ink", (0.006, 0.004, 0.003), 0.0, 0.6)
CERAMIC = principled("ceramic", (0.011, 0.0105, 0.010), 0.0, 0.42, vary=0.08, vary_scale=14, bump=0.22, bump_scale=60)
DARK = principled("dark", (0.10, 0.052, 0.02), 1.0, 0.3, vary=0.08, vary_scale=12)
SILICON = principled("silicon", (0.022, 0.013, 0.007), 0.35, 0.16, vary=0.04, vary_scale=5)
PULSE = pulse_material()

# the die
die_z = -0.42
slab("die", 10, 10, die_z, Z, SILICON, bevel=0.02)
GLOWS = []
for b, fn in zip(BLOCKS, (block_home, block_letters, block_compiler, block_lab, block_atlas, block_display)):
    g, d, l = [], [], []
    fn(b, g, d, l)
    m = glow("glow_" + b[0])
    GLOWS.append(m)
    boxes(b[0] + "_gold", g, GOLD_FINE)
    boxes(b[0] + "_dark", d, DARK)
    boxes(b[0] + "_lit", l, m)

g, d, l = [], [], []
hokie_bird(g, d, l)
BIRD = glow("glow_bird")
boxes("bird_gold", g, GOLD_FINE)
boxes("bird_dark", d, DARK)
boxes("bird_lit", l, BIRD)

# filler cells beside the bird
filler = []
fill_cells((1.62, -4.18, 2.86, -2.95), filler, pitch=0.07, density=0.8)
fill_cells((3.96, -4.18, 4.2, -2.95), filler, pitch=0.07, density=0.8)
boxes("filler", filler, DARK)

# pad ring, seal ring and the thin tracks from pads into the core
pads, fine = [], []
PER_SIDE = 22
pad_at = [(-4.45 + i * 8.9 / (PER_SIDE - 1)) for i in range(PER_SIDE)]
for p in pad_at:
    r = 0.13
    for x, y in ((p, 4.7), (p, -4.7), (4.7, p), (-4.7, p)):
        pads.append((x - r, y - r, x + r, y + r, Z, Z + 0.035))
    for k in range(-1, 2):
        q = p + k * 0.07
        fine += [(q - 0.012, 4.22, q + 0.012, 4.57, Z, Z + 0.02), (q - 0.012, -4.57, q + 0.012, -4.22, Z, Z + 0.02),
                 (4.22, q - 0.012, 4.57, q + 0.012, Z, Z + 0.02), (-4.57, q - 0.012, -4.22, q + 0.012, Z, Z + 0.02)]
for k, t in ((4.93, 0.016), (4.97, 0.01)):
    fine += [(-k, k - t, k, k, Z, Z + 0.03), (-k, -k, k, -k + t, Z, Z + 0.03), (-k, -k, -k + t, k, Z, Z + 0.03), (k - t, -k, k, k, Z, Z + 0.03)]
boxes("pads", pads, GOLD)
boxes("fine", fine, GOLD_FINE)

# buses that join the blocks. t runs from one block's number to the next so a pulse can travel with the camera
bus, bus_t = [], []


def bus_run(points, t0, t1, lanes=7, pitch=0.034, width=0.015):
    """a bundle of lanes through points, cut into short pieces so the pulse has a smooth edge"""
    length = sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in zip(points, points[1:]))
    done = 0
    for a, b in zip(points, points[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        seg = abs(dx) + abs(dy)
        n = max(1, int(seg / 0.06))
        for i in range(n):
            u0, u1 = i / n, (i + 1) / n
            for lane in range(lanes):
                o = (lane - (lanes - 1) / 2) * pitch
                ends = [(a[0] + dx * u, a[1] + dy * u) for u in (u0, u1)]
                if dx:
                    ends = [(x, y + o) for x, y in ends]
                    box = (min(ends[0][0], ends[1][0]), ends[0][1] - width / 2, max(ends[0][0], ends[1][0]), ends[0][1] + width / 2)
                else:
                    ends = [(x + o, y) for x, y in ends]
                    box = (ends[0][0] - width / 2, min(ends[0][1], ends[1][1]), ends[0][0] + width / 2, max(ends[0][1], ends[1][1]))
                bus.append((*box, Z, Z + 0.03))
                t = t0 + (t1 - t0) * (done + seg * (u0 + u1) / 2) / length
                bus_t.append([t] * 12)
        done += seg


bus_run([(-2.6, 0.0), (0.5, 0.0)], 0, 1)
bus_run([(0.5, 0.0), (3.1, 0.0)], 1, 2)
bus_run([(4.32, 2.2), (4.32, -1.5)], 2, 3, lanes=4)
bus_run([(1.45, -1.5), (1.45, -3.6)], 3, 4, lanes=5)
bus_run([(-1.0, -4.3), (-3.1, -4.3)], 4, 5, lanes=4)
bus_run([(-0.75, 0.3), (-0.75, 4.1)], 0, 1, lanes=5)
bus_run([(1.85, 0.3), (1.85, 4.1)], 1, 2, lanes=5)
bus_run([(-1.85, -0.3), (-1.85, -4.1)], 4, 5, lanes=5)
bus_run([(-4.2, 0.0), (-2.6, 0.0)], -1, 0)
bus_run([(3.1, 0.0), (4.2, 0.0)], 2, 3)
boxes("bus", bus, PULSE, attr=np.array(bus_t), chamfer=0.05)

# package: a black ceramic tray with a stepped cavity, gold floor and gold fingers
pack = slab("package", 19, 19, -1.9, 0.75, CERAMIC, bevel=0.12, corner=0.9)
c1 = slab("cut_a", 13.4, 13.4, 0.1, 2, CERAMIC, bevel=0, corner=0.35)
c2 = slab("cut_b", 10.9, 10.9, -0.45, 2, CERAMIC, bevel=0, corner=0.2)
cut(pack, c1)
cut(pack, c2)
slab("floor", 10.86, 10.86, -0.5, -0.43, GOLD, bevel=0)
seal = slab("seal", 15.4, 15.4, 0.7, 0.79, GOLD, bevel=0.02, corner=0.6)
cs = slab("cut_c", 13.8, 13.8, 0, 2, GOLD, bevel=0, corner=0.45)
cut(seal, cs)

# bond wires from the pads to the fingers, and the leads outside the package
fingers, leads = [], []
wire_curve = bpy.data.curves.new("wires", "CURVE")
wire_curve.dimensions = "3D"
wire_curve.bevel_depth = 0.026
wire_curve.bevel_resolution = 4
wire_curve.resolution_u = 14
for side in range(4):
    a = side * math.pi / 2
    ca, sa = round(math.cos(a)), round(math.sin(a))

    def turn(x, y):
        return x * ca - y * sa, x * sa + y * ca

    def turned(x0, y0, x1, y1, z0, z1):
        p, q = turn(x0, y0), turn(x1, y1)
        return (min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]), z0, z1)

    for i, p in enumerate(pad_at):
        fan = p * 1.28
        fingers.append(turned(fan - 0.09, 5.62, fan + 0.09, 6.5, 0.1, 0.125))
        sp = wire_curve.splines.new("BEZIER")
        sp.bezier_points.add(1)
        jitter = rng.uniform(-0.05, 0.05)
        s = turn(p, 4.7)
        e = turn(fan, 5.95)
        up1 = turn(p + (fan - p) * 0.05, 4.78)
        up2 = turn(p + (fan - p) * 0.8, 5.6)
        b0, b1 = sp.bezier_points
        b0.co, b1.co = (*s, Z + 0.045), (*e, 0.135)
        for pt in (b0, b1):
            pt.handle_left_type = pt.handle_right_type = "FREE"
        b0.handle_right, b0.handle_left = (*up1, 0.95 + jitter), (*s, Z)
        b1.handle_left, b1.handle_right = (*up2, 0.85 + jitter), (*e, 0.1)
        lead = p * 1.86
        leads.append((side, lead))
boxes("fingers", fingers, GOLD)
wires = bpy.data.objects.new("wires", wire_curve)
wire_curve.materials.append(GOLD)
bpy.context.collection.objects.link(wires)
balls = [(x0 + 0.06, y0 + 0.06, x1 - 0.06, y1 - 0.06, Z + 0.03, Z + 0.075) for x0, y0, x1, y1, _, _ in pads]
boxes("balls", balls, GOLD, chamfer=0.3)

# gull wing leads, one swept profile each
profile = [(9.3, -0.55), (10.3, -0.55), (10.55, -0.68), (10.85, -2.0), (11.1, -2.2), (12.1, -2.2)]
verts, faces = [], []
for side, at in leads:
    a = side * math.pi / 2
    ca, sa = math.cos(a), math.sin(a)
    base = len(verts)
    for (r, z) in profile:
        for dx, dz in ((-0.17, 0), (0.17, 0), (0.17, 0.1), (-0.17, 0.1)):
            x, y = at + dx, r
            verts.append((x * ca - y * sa, x * sa + y * ca, z + dz))
    for k in range(len(profile) - 1):
        for q in range(4):
            i0, i1 = base + k * 4 + q, base + k * 4 + (q + 1) % 4
            faces.append((i0, i1, i1 + 4, i0 + 4))
    end = base + (len(profile) - 1) * 4
    faces.append((end, end + 1, end + 2, end + 3))
leads_ob = add_mesh("leads", verts, faces, GOLD)
bv = leads_ob.modifiers.new("bevel", "BEVEL")
bv.width = 0.022
bv.segments = 2

# the lid, with the marking cut into it
lid_root = bpy.data.objects.new("lid_root", None)
bpy.context.collection.objects.link(lid_root)
lid = slab("lid", 15.0, 15.0, 0.0, 0.26, LID, bevel=0.05, corner=0.55, parent=lid_root)


def engrave(text, size, y, x=0.0, align="CENTER", spacing=1.0, font="C:/Windows/Fonts/segoeuil.ttf"):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body = text
    cu.size = size
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.space_character = spacing
    cu.extrude = 0.006
    if os.path.exists(font):
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    ob = bpy.data.objects.new("text", cu)
    ob.location = (x, y, 0.258)
    cu.materials.append(INK)
    bpy.context.collection.objects.link(ob)
    ob.parent = lid_root


engrave("PHONE HSENG", 1.62, 0.6, spacing=1.08, font="C:/Windows/Fonts/segoeui.ttf")
engrave("PH-1    BLACKSBURG VA    2028", 0.56, -1.05, spacing=1.2, font="C:/Windows/Fonts/segoeui.ttf")
# the dot that marks pin one
bpy.ops.mesh.primitive_cylinder_add(radius=0.26, depth=0.01, location=(-6.3, -6.3, 0.26), vertices=64)
dot = bpy.context.object
dot.data.materials.append(INK)
dot.parent = lid_root

# three metal layers that lift off the die
LAYERS = []


def layer(items_by_mat, name):
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    for k, (mat, items) in enumerate(items_by_mat):
        boxes(f"{name}_{k}", items, mat, parent=root)
    LAYERS.append(root)


L = 4.2
# bottom layer: fine signal routing
sig, sig_lit = [], []
LAYER_GLOW = [glow(f"glow_layer{i}") for i in range(3)]
for _ in range(1500):
    x, y = rng.uniform(-L, L), rng.uniform(-L, L)
    x, y = round(x / 0.07) * 0.07, round(y / 0.07) * 0.07
    n1, n2 = rng.choice([-1, 1]) * rng.uniform(0.2, 1.7), rng.choice([-1, 1]) * rng.uniform(0.2, 1.7)
    xe, ye = max(-L, min(L, x + n1)), max(-L, min(L, y + n2))
    t = sig_lit if rng.random() < 0.05 else sig
    t.append((min(x, xe), y, max(x, xe) + 0.026, y + 0.026, 0, 0.03))
    t.append((xe, min(y, ye), xe + 0.026, max(y, ye) + 0.026, 0, 0.03))
    t.append((x - 0.02, y - 0.02, x + 0.046, y + 0.046, -0.05, 0.036))
layer([(GOLD_FINE, sig), (LAYER_GLOW[0], sig_lit)], "layer_a")
# middle layer: bars with rows of vias
mid, mid_lit = [], []
for i in range(43):
    y = -L + i * 0.2
    gaps = sorted(rng.uniform(-L, L) for _ in range(rng.choice([1, 2, 3])))
    xs = [-L, *gaps, L]
    for a, b in zip(xs, xs[1:]):
        if b - a > 0.3:
            (mid_lit if rng.random() < 0.09 else mid).append((a + 0.05, y - 0.045, b - 0.05, y + 0.045, 0, 0.05))
    for q in range(26):
        x = rng.uniform(-L, L)
        mid.append((x - 0.03, y - 0.03, x + 0.03, y + 0.03, -0.09, 0.07))
layer([(GOLD_FINE, mid), (LAYER_GLOW[1], mid_lit)], "layer_b")
# top layer: the heavy power mesh
top, top_lit = [], []
for i in range(15):
    p = -L + i * 2 * L / 14
    top.append((p - 0.1, -L - 0.1, p + 0.1, L + 0.1, 0, 0.1))
    if i % 2:
        top.append((-L - 0.1, p - 0.075, L + 0.1, p + 0.075, -0.09, -0.005))
        top_lit.append((-L, p - 0.012, L, p + 0.012, -0.005, 0.004))
layer([(GOLD, top), (LAYER_GLOW[2], top_lit)], "layer_c")

# ---------- lights and camera ----------

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)


def area(name, size, size_y, color):
    li = bpy.data.lights.new(name, "AREA")
    li.shape = "RECTANGLE"
    li.size, li.size_y = size, size_y
    li.color = color
    ob = bpy.data.objects.new(name, li)
    ob.visible_camera = False
    bpy.context.collection.objects.link(ob)
    return ob


KEY = area("key", 1.6, 16, (1.0, 0.86, 0.68))
FILL = area("fill", 14, 14, (1.0, 0.72, 0.45))
RIM = area("rim", 20, 1.2, (1.0, 0.9, 0.78))
SIDE = area("side", 3, 18, (1.0, 0.8, 0.56))  # picks out the package edge and leads the key light misses

cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
bpy.context.collection.objects.link(cam)
scene.camera = cam
cam_data.dof.use_dof = True
cam_data.sensor_width = 36
cam_data.clip_end = 400


def place(ob, pos, look):
    ob.location = pos
    ob.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()


def smooth(x, a, b):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * t * (t * (6 * t - 15) + 10)


# camera keys: frame, target xyz, distance, azimuth, elevation, aperture, sideways shift
# azimuth 0 looks along +y. shift moves the subject right to leave room for the words
KEYS = [
    (0, (0, 0, -0.4), 98, -34, 27, 5.0, 0.14),
    (INTRO_END, (0, 0, -0.4), 93, -27, 32, 5.0, 0.14),
    (LID_END, (0, 0, 1.4), 66, -8, 31, 3.0, 0.16),
    (155, (0, 0, 2.4), 46, 16, 22, 2.4, 0.19),
    (LAYERS_END, (0, 0, 2.4), 42, 32, 26, 2.4, 0.19),
]
VIEWS = [(-28, 38, 10.4), (-14, 42, 9.8), (16, 46, 10.2), (30, 36, 8.6), (12, 40, 10.2), (-22, 40, 9.8)]
for i, (b, (az, el, dist)) in enumerate(zip(BLOCKS, VIEWS)):
    f = TOUR_START + i * STOP
    # the camera keeps drifting while each block's words are on screen, then travels
    KEYS.append((f, (b[1], b[2], 0.05), dist, az, el, 0.55, 0.17))
    KEYS.append((f + STOP * 0.55, (b[1], b[2], 0.05), dist * 0.93, az + 6, el + 2, 0.55, 0.17))
KEYS.append((LAST, (0, 0, -0.4), 106, 0, 82, 3.0, 0.0))


def camera_at(f):
    """monotone cubic through the keys, so the camera never overshoots a stop"""
    xs = np.array([k[0] for k in KEYS], float)
    ys = np.array([[*k[1], math.log(k[2]), *k[3:]] for k in KEYS], float)
    d = np.diff(ys, axis=0) / np.diff(xs)[:, None]
    m = np.zeros_like(ys)
    same = d[:-1] * d[1:] > 0
    m[1:-1] = np.where(same, 2 * d[:-1] * d[1:] / np.where(same, d[:-1] + d[1:], 1), 0)
    i = min(len(xs) - 2, max(0, int(np.searchsorted(xs, f, "right") - 1)))
    h = xs[i + 1] - xs[i]
    t = (f - xs[i]) / h
    v = ((2 * t**3 - 3 * t**2 + 1) * ys[i] + (t**3 - 2 * t**2 + t) * h * m[i]
         + (-2 * t**3 + 3 * t**2) * ys[i + 1] + (t**3 - t**2) * h * m[i + 1])
    return v[:3], math.exp(v[3]), v[4], v[5], v[6], v[7]


def around(target, dist, az, el):
    a, e = math.radians(az), math.radians(el)
    return (target[0] + dist * math.cos(e) * math.sin(a), target[1] - dist * math.cos(e) * math.cos(a), target[2] + dist * math.sin(e))


def set_glow(mat, v):
    mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = v


def pose(f):
    target, dist, az, el, fstop, shift = camera_at(f)
    macro = smooth(f, LAYERS_END, TOUR_START) * (1 - smooth(f, TOUR_END - 14, LAST - 8))

    # portrait screens are narrow: back off until the same width fits, and lift the subject above the words
    if args.portrait:
        dist *= 1.75 - 0.35 * macro - 0.25 * smooth(f, TOUR_END, LAST)
        cam_data.shift_x, cam_data.shift_y = 0, -0.17 * smooth(f, INTRO_END, LID_END) * (1 - smooth(f, TOUR_END, LAST))
    else:
        cam_data.shift_x, cam_data.shift_y = -shift, 0
    cam_data.lens = 85
    place(cam, around(target, dist, az, el), target)
    cam_data.dof.focus_distance = dist
    cam_data.dof.aperture_fstop = fstop * (dist / 40 if macro < 0.5 else 0.42)

    # the lid lifts, tips towards the light and leaves
    up = smooth(f, INTRO_END, LID_END + 22)
    lid_root.location = (0, 2.0 * up, 0.79 + 26 * up ** 1.7)
    lid_root.rotation_euler = (math.radians(-34 * up), math.radians(9 * up), math.radians(-14 * up))
    for ob in [lid, *lid_root.children]:
        ob.hide_render = f > LID_END + 24

    # the layers rise one after another, then leave past the camera
    for i, root in enumerate(LAYERS):
        rise = smooth(f, 96 + (2 - i) * 12, 150 + (2 - i) * 10)
        leave = smooth(f, LAYERS_END - 12 - i * 5, TOUR_START - 6 - i * 5)
        root.location = (0, 0, 0.34 + i * 0.16 + rise * (1.0 + i * 1.65) + 34 * leave ** 1.6)
        for ob in root.children:
            ob.hide_render = leave > 0.98
        on = smooth(f, 135 + (2 - i) * 20, 147 + (2 - i) * 20)
        set_glow(LAYER_GLOW[i], 2.6 * on)

    # each block lights as the camera reaches it, and all of them at the end
    finale = smooth(f, TOUR_END - 6, LAST - 12)
    for i, m in enumerate(GLOWS):
        s = TOUR_START + i * STOP
        on = smooth(f, s - 20, s - 2) * (1 - smooth(f, s + STOP - 14, s + STOP + 8) * (1 if i < 5 else 0))
        opened = 0.5 * smooth(f, LID_END - 25, LID_END + 20)
        set_glow(m, max(opened, 1.7 * on, 2.0 * finale))
    set_glow(BIRD, max(0.3, 2.4 * finale))
    PULSE.node_tree.nodes["head"].outputs[0].default_value = (
        -1 + 1 * smooth(f, LAYERS_END, TOUR_START) + sum(smooth(f, TOUR_START + i * STOP + STOP * 0.5, TOUR_START + (i + 1) * STOP) for i in range(6)))

    # lights. wide shots use one long strip that sweeps across the lid, macro shots keep the strips close and low
    wake = smooth(f, 0, 34)
    sweep = -70 + 95 * smooth(f, 0, INTRO_END) + 70 * smooth(f, INTRO_END, LAYERS_END) * 1.0
    wide_key = Vector(around((0, 0, 0), 26, 180 + sweep, 34))
    near_key = Vector(around(target, 7.5, az + 180 + 34 * math.sin(f * 0.052), 40))
    wide_rim = Vector(around((0, 0, 0), 30, 180 + az * 0.4, 17))
    near_rim = Vector(around(target, 9.0, az + 180, 16))
    place(KEY, wide_key.lerp(near_key, macro), target)
    place(RIM, wide_rim.lerp(near_rim, macro), target)
    place(FILL, Vector(around((0, 0, 0), 30, az - 60, 58)).lerp(Vector(around(target, 11, az - 75, 50)), macro), target)
    KEY.data.size, KEY.data.size_y = 3.4 - 2.2 * macro, 18 - 11 * macro
    KEY.data.energy = (3400 * wake) * (1 - macro) + 260 * macro
    RIM.data.size, RIM.data.size_y = 24 - 15 * macro, 1.6 - 0.9 * macro
    RIM.data.energy = (2600 * smooth(f, 0, 16)) * (1 - macro) + 230 * macro
    # for the last overhead shot the side light and the key face each other, so both edges are lit
    end = smooth(f, TOUR_END, LAST - 10)
    place(SIDE, around((0, 0, -0.5), 30, az + 78, 14 + 24 * end), (0, 0, -0.5))
    SIDE.data.energy = (2300 * wake + 1500 * end) * (1 - macro)
    KEY.location = KEY.location.lerp(Vector((-27, 6, 21)), end)
    KEY.rotation_euler = (-KEY.location).to_track_quat("-Z", "Y").to_euler() if end > 0 else KEY.rotation_euler
    FILL.data.size = FILL.data.size_y = 16 - 11 * macro
    FILL.data.energy = (700 * wake) * (1 - macro) + 42 * macro


# ---------- render ----------

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for dev in prefs.devices:
    dev.use = dev.type == "OPTIX"
c = scene.cycles
c.device = "GPU"
c.samples = args.samples
c.adaptive_threshold = 0.015
c.use_denoising = True
c.denoiser = "OPENIMAGEDENOISE"
c.denoising_use_gpu = True
c.max_bounces = 6
c.sample_clamp_indirect = 6
c.seed = 3  # the same noise in every frame, so scrubbing doesn't shimmer
scene.render.use_persistent_data = True
scene.render.resolution_x, scene.render.resolution_y = (900, 1600) if args.portrait else (1920, 1080)
scene.render.resolution_percentage = args.scale
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"

if args.frames:
    todo = [int(x) for x in args.frames.split(",")]
elif args.range:
    todo = range(args.range[0], args.range[1] + 1)
else:
    todo = range(LAST + 1)
os.makedirs(args.out, exist_ok=True)
for f in todo:
    path = os.path.join(args.out, f"{f:04d}.png")
    if os.path.exists(path):
        continue  # a stopped render picks up where it left off
    pose(f)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
