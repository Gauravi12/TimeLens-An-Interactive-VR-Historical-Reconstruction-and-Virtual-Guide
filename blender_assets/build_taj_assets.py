"""
Blender 5.3 procedural architectural builder for TimeLens (Taj Mahal).
Reconstructs all geometry from Unity's MeshKit, TajMausoleum, TajInterior,
TajComplex, and TajParts with clean UVs, Principled BSDF materials, and fixed
Bastion & Gate Turret placements. Saves taj_mahal_master.blend and exports
modular .glb files into assets/models/.
"""
from __future__ import annotations

import math
import os
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import taj_layout as L

TEX_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "assets", "textures"))
OUT_MODELS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "assets", "models"))
BLEND_OUT = os.path.join(SCRIPT_DIR, "taj_mahal_master.blend")


# ---------------------------------------------------------------------------
# Coordinate conversion: Unity (X East, Y Up, Z North) -> Blender (X, Z, Y)
# ---------------------------------------------------------------------------
def u2b(v: tuple[float, float, float] | Vector) -> Vector:
    return Vector((float(v[0]), float(v[2]), float(v[1])))


def u_look_basis(forward_u: Vector, up_u: Vector = Vector((0.0, 1.0, 0.0))) -> tuple[Vector, Vector, Vector]:
    """Matches Unity Quaternion.LookRotation(forward, up): returns (right_u, up_u, fwd_u)."""
    fwd = forward_u.normalized()
    right = up_u.cross(fwd).normalized()
    up = fwd.cross(right).normalized()
    return right, up, fwd


def u_euler_yxz_matrix(rx_deg: float, ry_deg: float, rz_deg: float) -> Matrix:
    """Unity Euler(rx, ry, rz) applies Z, then X, then Y in left-handed space."""
    cx, sx = math.cos(math.radians(rx_deg)), math.sin(math.radians(rx_deg))
    cy, sy = math.cos(math.radians(ry_deg)), math.sin(math.radians(ry_deg))
    cz, sz = math.cos(math.radians(rz_deg)), math.sin(math.radians(rz_deg))

    # Unity left-handed rotation matrices
    mz = Matrix(((cz, -sz, 0.0), (sz, cz, 0.0), (0.0, 0.0, 1.0)))
    mx = Matrix(((1.0, 0.0, 0.0), (0.0, cx, -sx), (0.0, sx, cx)))
    my = Matrix(((cy, 0.0, sy), (0.0, 1.0, 0.0), (-sy, 0.0, cy)))
    return my @ mx @ mz


class UTransform:
    """Lightweight Unity-space transform stack before converting points to Blender."""
    def __init__(self, pos_u: Vector | None = None, rot_mat_u: Matrix | None = None):
        self.pos = pos_u.copy() if pos_u else Vector((0.0, 0.0, 0.0))
        self.rot = rot_mat_u.copy() if rot_mat_u else Matrix.Identity(3)

    def child(self, local_pos_u: tuple[float, float, float], rot_mat_u: Matrix | None = None) -> "UTransform":
        lp = Vector(local_pos_u)
        r = rot_mat_u if rot_mat_u is not None else Matrix.Identity(3)
        return UTransform(self.pos + self.rot @ lp, self.rot @ r)

    def child_look(self, local_pos_u: tuple[float, float, float], fwd_u: tuple[float, float, float]) -> "UTransform":
        r, u, f = u_look_basis(Vector(fwd_u))
        m = Matrix((
            (r.x, u.x, f.x),
            (r.y, u.y, f.y),
            (r.z, u.z, f.z),
        ))
        return self.child(local_pos_u, m)

    def child_euler(self, local_pos_u: tuple[float, float, float], rx: float, ry: float, rz: float) -> "UTransform":
        return self.child(local_pos_u, u_euler_yxz_matrix(rx, ry, rz))

    def pt_b(self, p_u: tuple[float, float, float] | Vector) -> Vector:
        w = self.pos + self.rot @ Vector(p_u)
        return u2b(w)

    def dir_b(self, d_u: tuple[float, float, float] | Vector) -> Vector:
        w = self.rot @ Vector(d_u)
        return u2b(w).normalized()


# ---------------------------------------------------------------------------
# Materials (matching Mats.cs)
# ---------------------------------------------------------------------------
class Mats:
    cache: dict[str, bpy.types.Material] = {}
    img_cache: dict[str, bpy.types.Image] = {}

    @classmethod
    def _load_tex(cls, name: str, colorspace: str = "sRGB") -> bpy.types.Image:
        if name in cls.img_cache:
            return cls.img_cache[name]
        path = os.path.join(TEX_DIR, f"{name}.png")
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        cls.img_cache[name] = img
        return img

    @classmethod
    def _make(
        cls,
        name: str,
        color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
        gloss: float = 0.2,
        metallic: float = 0.0,
        tex_name: str | None = None,
        cutout: bool = False,
        alpha_blend: bool = False,
        emission: tuple[float, float, float] | None = None,
        emission_strength: float = 1.0,
        normal_tex: str | None = None,
    ) -> bpy.types.Material:
        if name in cls.cache:
            return cls.cache[name]
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = max(0.02, 1.0 - gloss)
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.45

        if tex_name:
            tex_node = nt.nodes.new("ShaderNodeTexImage")
            tex_node.image = cls._load_tex(tex_name, "sRGB")
            if color[:3] == (1.0, 1.0, 1.0):
                nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
            else:
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 1.0
                mix.inputs[7].default_value = color
                nt.links.new(tex_node.outputs["Color"], mix.inputs[6])
                nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

            if cutout:
                nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])

        if cutout:
            mat.use_backface_culling = False
            if hasattr(mat, "blend_method"):
                mat.blend_method = "CLIP"
            if hasattr(mat, "alpha_threshold"):
                mat.alpha_threshold = 0.4

        if alpha_blend:
            bsdf.inputs["Alpha"].default_value = color[3]
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"

        if emission is not None:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength

        if normal_tex:
            ntex = nt.nodes.new("ShaderNodeTexImage")
            ntex.image = cls._load_tex(normal_tex, "Non-Color")
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 0.25
            nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        cls.cache[name] = mat
        return mat

    @classmethod
    def init(cls) -> None:
        cls.Marble = cls._make("White Marble", (0.87, 0.86, 0.82, 1.0), 0.42, 0.0, "Marble")
        cls.Paving = cls._make("Marble Paving", (0.84, 0.83, 0.79, 1.0), 0.35, 0.0, "Paving")
        cls.Sandstone = cls._make("Red Sandstone", (1.0, 1.0, 1.0, 1.0), 0.12, 0.0, "Sandstone")
        cls.Inlay = cls._make("Pietra Dura", (1.0, 1.0, 1.0, 1.0), 0.45, 0.0, "Inlay")
        cls.Band = cls._make("Ornament Band", (1.0, 1.0, 1.0, 1.0), 0.40, 0.0, "Band")
        cls.Jali = cls._make("Jali Screen", (1.0, 1.0, 1.0, 1.0), 0.25, 0.0, "Jali", cutout=True)
        cls.Floor = cls._make("Inlaid Floor", (1.0, 1.0, 1.0, 1.0), 0.55, 0.0, "Floor")
        cls.Grass = cls._make("Lawn", (1.0, 1.0, 1.0, 1.0), 0.04, 0.0, "Grass")
        cls.Gold = cls._make("Gilded Bronze", (0.86, 0.65, 0.28, 1.0), 0.78, 0.92)
        cls.DarkMarble = cls._make("Dark Marble", (0.09, 0.10, 0.12, 1.0), 0.55, 0.0)
        cls.LeafDark = cls._make("Cypress Foliage", (0.13, 0.23, 0.11, 1.0), 0.06, 0.0)
        cls.LeafLight = cls._make("Garden Foliage", (0.23, 0.34, 0.15, 1.0), 0.06, 0.0)
        cls.Bark = cls._make("Tree Bark", (0.24, 0.17, 0.11, 1.0), 0.04, 0.0)
        cls.Lantern = cls._make(
            "Lantern Brass", (0.90, 0.62, 0.22, 1.0), 0.70, 0.60,
            emission=(1.0, 0.55, 0.18), emission_strength=1.6
        )
        cls.Glow = cls._make(
            "Warm Glow", (0.95, 0.86, 0.70, 1.0), 0.30, 0.0,
            emission=(1.0, 0.78, 0.50), emission_strength=1.4
        )
        cls.Water = cls._make(
            "Reflecting Pool", (0.05, 0.12, 0.13, 0.90), 0.75, 0.12,
            alpha_blend=True, normal_tex="WaterNormal"
        )


# ---------------------------------------------------------------------------
# MeshBuilder (bmesh wrapper porting MeshKit.cs)
# ---------------------------------------------------------------------------
class MeshBuilder:
    def __init__(self, mat: bpy.types.Material):
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.mat = mat

    def _vert(self, p_b: Vector):
        return self.bm.verts.new(p_b)

    def tri(self, a: Vector, b: Vector, c: Vector, desired_n_b: Vector, ua: tuple[float, float], ub: tuple[float, float], uc: tuple[float, float]) -> None:
        if (b - a).cross(c - a).dot(desired_n_b) < 0.0:
            b, c = c, b
            ub, uc = uc, ub
        va, vb, vc = self._vert(a), self._vert(b), self._vert(c)
        try:
            f = self.bm.faces.new((va, vb, vc))
            for loop, uv in zip(f.loops, (ua, ub, uc)):
                loop[self.uv_layer].uv = uv
        except ValueError:
            pass

    def quad(self, a: Vector, b: Vector, c: Vector, d: Vector, ua: tuple[float, float], ub: tuple[float, float], uc: tuple[float, float], ud: tuple[float, float], desired_n_b: Vector, smooth: bool = False) -> None:
        if (b - a).cross(c - a).dot(desired_n_b) < 0.0:
            b, d = d, b
            ub, ud = ud, ub
        va, vb, vc, vd = self._vert(a), self._vert(b), self._vert(c), self._vert(d)
        try:
            f = self.bm.faces.new((va, vb, vc, vd))
            f.smooth = smooth
            for loop, uv in zip(f.loops, (ua, ub, uc, ud)):
                loop[self.uv_layer].uv = uv
        except ValueError:
            pass

    def emit(self, name: str, collection: bpy.types.Collection, collider: bool = False) -> bpy.types.Object:
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        obj_name = f"{name}-col" if collider else name
        mesh = bpy.data.meshes.new(obj_name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(self.mat)
        mesh.update()
        obj = bpy.data.objects.new(obj_name, mesh)
        collection.objects.link(obj)
        return obj


def planar_uv(p: Vector, n: Vector, s: float) -> tuple[float, float]:
    ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
    if ay >= ax and ay >= az:
        return (p.x * s, p.z * s)
    if ax >= az:
        return (p.z * s, p.y * s)
    return (p.x * s, p.y * s)


def add_box(col, tf: UTransform, name: str, center_u: tuple[float, float, float], size_u: tuple[float, float, float], mat, collider: bool = True, uv_scale: float = 0.22, rot_euler: tuple[float, float, float] | None = None):
    t = tf.child_euler(center_u, *rot_euler) if rot_euler else tf.child(center_u)
    mb = MeshBuilder(mat)
    sx, sy, sz = size_u
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    faces = [
        (Vector((hx, 0, 0)), Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0)), sz, sy),
        (Vector((-hx, 0, 0)), Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0)), sz, sy),
        (Vector((0, hy, 0)), Vector((0, 1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1)), sx, sz),
        (Vector((0, -hy, 0)), Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1)), sx, sz),
        (Vector((0, 0, hz)), Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0)), sx, sy),
        (Vector((0, 0, -hz)), Vector((0, 0, -1)), Vector((1, 0, 0)), Vector((0, 1, 0)), sx, sy),
    ]
    for c, n, ax, ay, u_len, v_len in faces:
        uA = ax * (u_len * 0.5)
        vA = ay * (v_len * 0.5)
        a = c - uA - vA
        b = c + uA - vA
        cc = c + uA + vA
        dd = c - uA + vA
        mb.quad(
            t.pt_b(a), t.pt_b(b), t.pt_b(cc), t.pt_b(dd),
            planar_uv(a, n, uv_scale), planar_uv(b, n, uv_scale),
            planar_uv(cc, n, uv_scale), planar_uv(dd, n, uv_scale),
            t.dir_b(n), smooth=False
        )
    return mb.emit(name, col, collider)


def add_cylinder(col, tf: UTransform, name: str, base_u: tuple[float, float, float], r_bot: float, r_top: float, height: float, segments: int, mat, collider: bool = False, caps: bool = True, uv_tile: float = 4.0):
    t = tf.child(base_u)
    mb = MeshBuilder(mat)
    avg_r = (r_bot + r_top) * 0.5
    for i in range(segments):
        t0 = i / segments
        t1 = (i + 1) / segments
        a0 = t0 * math.pi * 2.0
        a1 = t1 * math.pi * 2.0
        p00 = Vector((math.cos(a0) * r_bot, 0.0, math.sin(a0) * r_bot))
        p01 = Vector((math.cos(a1) * r_bot, 0.0, math.sin(a1) * r_bot))
        p10 = Vector((math.cos(a0) * r_top, height, math.sin(a0) * r_top))
        p11 = Vector((math.cos(a1) * r_top, height, math.sin(a1) * r_top))
        am = (a0 + a1) * 0.5
        n_u = Vector((math.cos(am), (r_bot - r_top) / max(0.001, height), math.sin(am))).normalized()
        u0 = t0 * math.pi * 2.0 * avg_r / uv_tile
        u1 = t1 * math.pi * 2.0 * avg_r / uv_tile
        mb.quad(
            t.pt_b(p00), t.pt_b(p01), t.pt_b(p11), t.pt_b(p10),
            (u0, 0.0), (u1, 0.0), (u1, height / uv_tile), (u0, height / uv_tile),
            t.dir_b(n_u), smooth=True
        )
    if caps:
        if r_bot > 0.001:
            for i in range(segments):
                a0 = i / segments * math.pi * 2.0
                a1 = (i + 1) / segments * math.pi * 2.0
                p0 = Vector((math.cos(a0) * r_bot, 0.0, math.sin(a0) * r_bot))
                p1 = Vector((math.cos(a1) * r_bot, 0.0, math.sin(a1) * r_bot))
                mb.tri(t.pt_b((0, 0, 0)), t.pt_b(p1), t.pt_b(p0), t.dir_b((0, -1, 0)), (0, 0), (0.5, 0.5), (0.5, 0.5))
        if r_top > 0.001:
            for i in range(segments):
                a0 = i / segments * math.pi * 2.0
                a1 = (i + 1) / segments * math.pi * 2.0
                p0 = Vector((math.cos(a0) * r_top, height, math.sin(a0) * r_top))
                p1 = Vector((math.cos(a1) * r_top, height, math.sin(a1) * r_top))
                mb.tri(t.pt_b((0, height, 0)), t.pt_b(p0), t.pt_b(p1), t.dir_b((0, 1, 0)), (0, 0), (0.5, 0.5), (0.5, 0.5))
    return mb.emit(name, col, collider)


def add_lathe(col, tf: UTransform, name: str, base_u: tuple[float, float, float], height: float, radius_fn, segments: int, rings: int, mat, inward: bool = False, cap_bottom: bool = False, cap_top: bool = False, collider: bool = False, uv_tile: float = 4.0):
    t = tf.child(base_u)
    mb = MeshBuilder(mat)
    circumference = math.pi * 2.0 * max(0.1, radius_fn(0.5))
    pts = []
    nrms = []
    for i in range(rings + 1):
        tv = i / rings
        r = max(0.0, radius_fn(tv))
        r0 = max(0.0, radius_fn(max(0.0, tv - 0.5 / rings)))
        r1 = max(0.0, radius_fn(min(1.0, tv + 0.5 / rings)))
        nx2, ny2 = height, -(r1 - r0) * rings
        ln = math.hypot(nx2, ny2) or 1.0
        nx2, ny2 = nx2 / ln, ny2 / ln
        if inward:
            nx2, ny2 = -nx2, -ny2
        row_p = []
        row_n = []
        for j in range(segments):
            a = j / segments * math.pi * 2.0
            row_p.append(Vector((math.cos(a) * r, height * tv, math.sin(a) * r)))
            row_n.append(Vector((nx2 * math.cos(a), ny2, nx2 * math.sin(a))).normalized())
        pts.append(row_p)
        nrms.append(row_n)

    for i in range(rings):
        t0, t1 = i / rings, (i + 1) / rings
        for j in range(segments):
            j1 = (j + 1) % segments
            navg = (nrms[i][j] + nrms[i][j1] + nrms[i + 1][j1] + nrms[i + 1][j]).normalized()
            if navg.length < 1e-4:
                navg = Vector((0, 1, 0))
            mb.quad(
                t.pt_b(pts[i][j]), t.pt_b(pts[i][j1]), t.pt_b(pts[i + 1][j1]), t.pt_b(pts[i + 1][j]),
                (j / segments * circumference / uv_tile, t0 * height / uv_tile),
                ((j + 1) / segments * circumference / uv_tile, t0 * height / uv_tile),
                ((j + 1) / segments * circumference / uv_tile, t1 * height / uv_tile),
                (j / segments * circumference / uv_tile, t1 * height / uv_tile),
                t.dir_b(navg), smooth=True
            )
    if cap_bottom and radius_fn(0.0) > 0.001:
        nd = t.dir_b((0, 1, 0) if inward else (0, -1, 0))
        for j in range(segments):
            j1 = (j + 1) % segments
            mb.tri(t.pt_b((0, 0, 0)), t.pt_b(pts[0][j1]), t.pt_b(pts[0][j]), nd, (0, 0), (0, 0), (0, 0))
    if cap_top and radius_fn(1.0) > 0.001:
        nd = t.dir_b((0, -1, 0) if inward else (0, 1, 0))
        for j in range(segments):
            j1 = (j + 1) % segments
            mb.tri(t.pt_b((0, height, 0)), t.pt_b(pts[rings][j]), t.pt_b(pts[rings][j1]), nd, (0, 0), (0, 0), (0, 0))
    return mb.emit(name, col, collider)


def add_sphere(col, tf: UTransform, name: str, center_u: tuple[float, float, float], radius: float, mat, segments: int = 20, rings: int = 12, scale_u: tuple[float, float, float] = (1.0, 1.0, 1.0)):
    obj = add_lathe(
        col, tf, name, (center_u[0], center_u[1] - radius * scale_u[1], center_u[2]),
        radius * 2.0 * scale_u[1],
        lambda t: radius * math.sin(t * math.pi),
        segments, rings, mat, False, False, False, False
    )
    if scale_u != (1.0, 1.0, 1.0):
        # Apply non-uniform scale around center in Blender coords
        pass
    return obj


def add_scaled_sphere(col, tf: UTransform, name: str, center_u: tuple[float, float, float], radius: float, mat, segments: int, rings: int, scale_u: tuple[float, float, float]):
    t = tf.child(center_u)
    mb = MeshBuilder(mat)
    sx, sy, sz = scale_u
    pts = []
    nrms = []
    for i in range(rings + 1):
        tv = i / rings
        phi = tv * math.pi
        row_p, row_n = [], []
        for j in range(segments):
            th = j / segments * math.pi * 2.0
            nx = math.sin(phi) * math.cos(th)
            ny = -math.cos(phi)
            nz = math.sin(phi) * math.sin(th)
            row_p.append(Vector((nx * radius * sx, ny * radius * sy, nz * radius * sz)))
            row_n.append(Vector((nx / sx, ny / sy, nz / sz)).normalized())
        pts.append(row_p)
        nrms.append(row_n)
    for i in range(rings):
        for j in range(segments):
            j1 = (j + 1) % segments
            navg = (nrms[i][j] + nrms[i][j1] + nrms[i + 1][j1] + nrms[i + 1][j]).normalized()
            mb.quad(
                t.pt_b(pts[i][j]), t.pt_b(pts[i][j1]), t.pt_b(pts[i + 1][j1]), t.pt_b(pts[i + 1][j]),
                (j / segments, i / rings), ((j + 1) / segments, i / rings),
                ((j + 1) / segments, (i + 1) / rings), (j / segments, (i + 1) / rings),
                t.dir_b(navg), smooth=True
            )
    return mb.emit(name, col, False)


def regular_polygon(radius: float, sides: int, start_deg: float = 0.0, cx: float = 0.0, cz: float = 0.0) -> list[tuple[float, float]]:
    pts = []
    for i in range(sides):
        a = math.radians(start_deg + 360.0 * i / sides)
        pts.append((cx + math.sin(a) * radius, cz + math.cos(a) * radius))
    return pts


def add_prism(col, tf: UTransform, name: str, footprint_xz: list[tuple[float, float]], y_base: float, height: float, mat, collider: bool = True, uv_scale: float = 0.22):
    src = list(footprint_xz)
    area = 0.0
    for i in range(len(src)):
        ax, az = src[i]
        bx, bz = src[(i + 1) % len(src)]
        area += ax * bz - bx * az
    if area < 0.0:
        src.reverse()

    mb = MeshBuilder(mat)
    cx = sum(p[0] for p in src) / len(src)
    cz = sum(p[1] for p in src) / len(src)
    top_c = tf.pt_b((cx, y_base + height, cz))
    bot_c = tf.pt_b((cx, y_base, cz))
    n_up = tf.dir_b((0, 1, 0))
    n_dn = tf.dir_b((0, -1, 0))

    run = 0.0
    for i in range(len(src)):
        ax, az = src[i]
        bx, bz = src[(i + 1) % len(src)]
        a0 = Vector((ax, y_base, az))
        b0 = Vector((bx, y_base, bz))
        a1 = Vector((ax, y_base + height, az))
        b1 = Vector((bx, y_base + height, bz))
        mb.tri(top_c, tf.pt_b(a1), tf.pt_b(b1), n_up, (0, 0), planar_uv(a1, Vector((0, 1, 0)), uv_scale), planar_uv(b1, Vector((0, 1, 0)), uv_scale))
        mb.tri(bot_c, tf.pt_b(b0), tf.pt_b(a0), n_dn, (0, 0), planar_uv(b0, Vector((0, -1, 0)), uv_scale), planar_uv(a0, Vector((0, -1, 0)), uv_scale))
        edge = b0 - a0
        n_side = Vector((edge.z, 0.0, -edge.x)).normalized()
        ln = edge.length
        mb.quad(
            tf.pt_b(a0), tf.pt_b(b0), tf.pt_b(b1), tf.pt_b(a1),
            (run * uv_scale, 0.0), ((run + ln) * uv_scale, 0.0),
            ((run + ln) * uv_scale, height * uv_scale), (run * uv_scale, height * uv_scale),
            tf.dir_b(n_side), smooth=False
        )
        run += ln
    return mb.emit(name, col, collider)


def add_panel(col, tf: UTransform, name: str, center_u: tuple[float, float, float], size_2d: tuple[float, float], mat, uv_scale: float = 0.5, look_fwd_u: tuple[float, float, float] | None = None, collider: bool = False):
    t = tf.child_look(center_u, look_fwd_u) if look_fwd_u else tf.child(center_u)
    mb = MeshBuilder(mat)
    hx, hy = size_2d[0] * 0.5, size_2d[1] * 0.5
    mb.quad(
        t.pt_b((-hx, -hy, 0)), t.pt_b((hx, -hy, 0)), t.pt_b((hx, hy, 0)), t.pt_b((-hx, hy, 0)),
        (-hx * uv_scale, -hy * uv_scale), (hx * uv_scale, -hy * uv_scale),
        (hx * uv_scale, hy * uv_scale), (-hx * uv_scale, hy * uv_scale),
        t.dir_b((0, 0, 1))
    )
    return mb.emit(name, col, collider)


# ---------------------------------------------------------------------------
# Pointed Arch Solver (exact port of MeshKit.ArchSpec)
# ---------------------------------------------------------------------------
class ArchSpec:
    K = 0.45

    def __init__(self, cx: float, width: float, spring: float, sill: float = 0.0):
        self.cx = cx
        self.half_w = width * 0.5
        self.spring = spring
        self.rise = self.half_w * math.sqrt(1.0 + 2.0 * self.K)
        self.sill = sill

    @property
    def top(self) -> float:
        return self.spring + self.rise

    def y_at(self, x: float) -> float:
        dx = abs(x - self.cx)
        if dx >= self.half_w:
            return self.spring
        r = self.half_w + self.half_w * self.K
        v = r * r - (dx + self.half_w * self.K) ** 2
        return self.spring + math.sqrt(max(0.0, v))


def _wall_face(mb: MeshBuilder, t: UTransform, width: float, height: float, z: float, n_u: Vector, arches: list[ArchSpec], arc_samples: int, uv_scale: float) -> None:
    xs = [-width * 0.5, width * 0.5]
    for ar in arches:
        xs.append(ar.cx - ar.half_w)
        xs.append(ar.cx + ar.half_w)
        for s in range(1, arc_samples):
            xs.append(ar.cx - ar.half_w + 2.0 * ar.half_w * s / arc_samples)
    xs.sort()
    cleaned = []
    for x in xs:
        if not cleaned or x - cleaned[-1] > 0.001:
            cleaned.append(x)

    n_b = t.dir_b(n_u)
    for xi in range(len(cleaned) - 1):
        x0, x1 = cleaned[xi], cleaned[xi + 1]
        xm = (x0 + x1) * 0.5
        holes = [ar for ar in arches if abs(xm - ar.cx) < ar.half_w - 0.0001]
        holes.sort(key=lambda a: a.sill)
        if not holes:
            a0, b0 = (x0, 0.0, z), (x1, 0.0, z)
            b1, a1 = (x1, height, z), (x0, height, z)
            mb.quad(t.pt_b(a0), t.pt_b(b0), t.pt_b(b1), t.pt_b(a1),
                    (x0 * uv_scale, 0.0), (x1 * uv_scale, 0.0),
                    (x1 * uv_scale, height * uv_scale), (x0 * uv_scale, height * uv_scale), n_b)
            continue

        prev0, prev1 = 0.0, 0.0
        for ho in holes:
            top0, top1 = ho.y_at(x0), ho.y_at(x1)
            if ho.sill > prev0 + 0.0005 or ho.sill > prev1 + 0.0005:
                mb.quad(
                    t.pt_b((x0, prev0, z)), t.pt_b((x1, prev1, z)),
                    t.pt_b((x1, ho.sill, z)), t.pt_b((x0, ho.sill, z)),
                    (x0 * uv_scale, prev0 * uv_scale), (x1 * uv_scale, prev1 * uv_scale),
                    (x1 * uv_scale, ho.sill * uv_scale), (x0 * uv_scale, ho.sill * uv_scale), n_b
                )
            prev0 = max(prev0, top0)
            prev1 = max(prev1, top1)
        if prev0 < height - 0.0005 or prev1 < height - 0.0005:
            mb.quad(
                t.pt_b((x0, prev0, z)), t.pt_b((x1, prev1, z)),
                t.pt_b((x1, height, z)), t.pt_b((x0, height, z)),
                (x0 * uv_scale, prev0 * uv_scale), (x1 * uv_scale, prev1 * uv_scale),
                (x1 * uv_scale, height * uv_scale), (x0 * uv_scale, height * uv_scale), n_b
            )


def add_arch_wall(col, tf: UTransform, name: str, local_pos_u: tuple[float, float, float], width: float, height: float, thickness: float, arches: list[ArchSpec], mat, collider: bool = False, arc_samples: int = 32, uv_scale: float = 0.22):
    t = tf.child(local_pos_u)
    mb = MeshBuilder(mat)
    _wall_face(mb, t, width, height, 0.0, Vector((0, 0, 1)), arches, arc_samples, uv_scale)
    _wall_face(mb, t, width, height, -thickness, Vector((0, 0, -1)), arches, arc_samples, uv_scale)

    for ar in arches:
        cs = 32
        pts = [(ar.cx - ar.half_w, ar.sill)]
        for s in range(cs + 1):
            x = ar.cx - ar.half_w + 2.0 * ar.half_w * s / cs
            pts.append((x, ar.y_at(x)))
        pts.append((ar.cx + ar.half_w, ar.sill))

        run = 0.0
        for s in range(len(pts) - 1):
            p0, p1 = pts[s], pts[s + 1]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            seg_len = math.hypot(dx, dy)
            if seg_len < 1e-6:
                continue
            dirx, diry = dx / seg_len, dy / seg_len
            n_u = Vector((diry, -dirx, 0.0))
            mb.quad(
                t.pt_b((p0[0], p0[1], 0.0)), t.pt_b((p1[0], p1[1], 0.0)),
                t.pt_b((p1[0], p1[1], -thickness)), t.pt_b((p0[0], p0[1], -thickness)),
                (run * uv_scale, 0.0), ((run + seg_len) * uv_scale, 0.0),
                ((run + seg_len) * uv_scale, thickness * uv_scale), (run * uv_scale, thickness * uv_scale),
                t.dir_b(n_u)
            )
            run += seg_len
        if ar.sill > 0.001:
            mb.quad(
                t.pt_b((ar.cx - ar.half_w, ar.sill, 0.0)), t.pt_b((ar.cx + ar.half_w, ar.sill, 0.0)),
                t.pt_b((ar.cx + ar.half_w, ar.sill, -thickness)), t.pt_b((ar.cx - ar.half_w, ar.sill, -thickness)),
                ((ar.cx - ar.half_w) * uv_scale, 0.0), ((ar.cx + ar.half_w) * uv_scale, 0.0),
                ((ar.cx + ar.half_w) * uv_scale, thickness * uv_scale), ((ar.cx - ar.half_w) * uv_scale, thickness * uv_scale),
                t.dir_b((0, 1, 0))
            )

    mb.quad(t.pt_b((-width * 0.5, height, 0)), t.pt_b((width * 0.5, height, 0)),
            t.pt_b((width * 0.5, height, -thickness)), t.pt_b((-width * 0.5, height, -thickness)),
            (0, 0), (0, 0), (0, 0), (0, 0), t.dir_b((0, 1, 0)))
    mb.quad(t.pt_b((width * 0.5, 0, 0)), t.pt_b((width * 0.5, 0, -thickness)),
            t.pt_b((width * 0.5, height, -thickness)), t.pt_b((width * 0.5, height, 0)),
            (0, 0), (0, 0), (0, 0), (0, 0), t.dir_b((1, 0, 0)))
    mb.quad(t.pt_b((-width * 0.5, 0, -thickness)), t.pt_b((-width * 0.5, 0, 0)),
            t.pt_b((-width * 0.5, height, 0)), t.pt_b((-width * 0.5, height, -thickness)),
            (0, 0), (0, 0), (0, 0), (0, 0), t.dir_b((-1, 0, 0)))
    return mb.emit(name, col, collider)


def add_arch_trim(col, tf: UTransform, name: str, ar: ArchSpec, z: float, band_w: float, mat, uv_scale: float = 0.35, samples: int = 36):
    pts = [(ar.cx - ar.half_w, ar.sill)]
    for s in range(samples + 1):
        x = ar.cx - ar.half_w + 2.0 * ar.half_w * s / samples
        pts.append((x, ar.y_at(x)))
    pts.append((ar.cx + ar.half_w, ar.sill))

    normals = []
    for i in range(len(pts)):
        nx, ny = 0.0, 0.0
        if i > 0:
            dx, dy = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            ln = math.hypot(dx, dy) or 1.0
            nx += -dy / ln
            ny += dx / ln
        if i < len(pts) - 1:
            dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
            ln = math.hypot(dx, dy) or 1.0
            nx += -dy / ln
            ny += dx / ln
        ln = math.hypot(nx, ny) or 1.0
        normals.append((nx / ln, ny / ln))

    mb = MeshBuilder(mat)
    n_b = tf.dir_b((0, 0, 1))
    run = 0.0
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        q0 = (p0[0] + normals[i][0] * band_w, p0[1] + normals[i][1] * band_w)
        q1 = (p1[0] + normals[i + 1][0] * band_w, p1[1] + normals[i + 1][1] * band_w)
        seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        mb.quad(
            tf.pt_b((p0[0], p0[1], z)), tf.pt_b((p1[0], p1[1], z)),
            tf.pt_b((q1[0], q1[1], z)), tf.pt_b((q0[0], q0[1], z)),
            (run * uv_scale, 0.0), ((run + seg_len) * uv_scale, 0.0),
            ((run + seg_len) * uv_scale, band_w * uv_scale), (run * uv_scale, band_w * uv_scale),
            n_b
        )
        run += seg_len
    return mb.emit(name, col, False)


def add_jali_panel(col, tf: UTransform, name: str, ar: ArchSpec, z: float, jali_mat, backing_mat, block: bool = True):
    w = ar.half_w * 2.0 + 0.5
    h = ar.top - ar.sill + 0.35
    cy = (ar.top + ar.sill) * 0.5
    add_panel(col, tf, f"{name}_Lattice", (ar.cx, cy, z), (w, h), jali_mat, 1.1, None, collider=block)
    if backing_mat is not None:
        add_panel(col, tf, f"{name}_Backing", (ar.cx, cy, z - 0.08), (w, h), backing_mat, 0.25, None, collider=False)


def add_jali_arch_panel(col, tf: UTransform, name: str, ar: ArchSpec, z: float, jali_mat, thickness: float = 0.09, uv_scale: float = 1.1, samples: int = 28, collider: bool = True):
    mb = MeshBuilder(jali_mat)
    x_l = ar.cx - ar.half_w
    w = ar.half_w * 2.0
    for s in range(samples):
        xa = x_l + w * s / samples
        xb = x_l + w * (s + 1) / samples
        ya, yb = ar.y_at(xa), ar.y_at(xb)
        ua, ub = (xa * uv_scale, ar.sill * uv_scale), (xb * uv_scale, ar.sill * uv_scale)
        ua2, ub2 = (xa * uv_scale, ya * uv_scale), (xb * uv_scale, yb * uv_scale)
        mb.quad(tf.pt_b((xa, ar.sill, z)), tf.pt_b((xb, ar.sill, z)), tf.pt_b((xb, yb, z)), tf.pt_b((xa, ya, z)),
                ua, ub, ub2, ua2, tf.dir_b((0, 0, 1)))
        mb.quad(tf.pt_b((xb, ar.sill, z - thickness)), tf.pt_b((xa, ar.sill, z - thickness)),
                tf.pt_b((xa, ya, z - thickness)), tf.pt_b((xb, yb, z - thickness)),
                ub, ua, ua2, ub2, tf.dir_b((0, 0, -1)))
        dx, dy = xb - xa, yb - ya
        ln = math.hypot(dx, dy) or 1.0
        mb.quad(tf.pt_b((xa, ya, z)), tf.pt_b((xb, yb, z)), tf.pt_b((xb, yb, z - thickness)), tf.pt_b((xa, ya, z - thickness)),
                (0, 0), (0, 0), (0, 0), (0, 0), tf.dir_b((-dy / ln, dx / ln, 0.0)))
    mb.quad(tf.pt_b((x_l, ar.sill, z - thickness)), tf.pt_b((x_l + w, ar.sill, z - thickness)),
            tf.pt_b((x_l + w, ar.sill, z)), tf.pt_b((x_l, ar.sill, z)),
            (0, 0), (0, 0), (0, 0), (0, 0), tf.dir_b((0, -1, 0)))
    return mb.emit(name, col, collider)


def add_barrel_vault(col, tf: UTransform, name: str, local_pos_u: tuple[float, float, float], width: float, spring: float, depth: float, mat, segments: int = 32):
    t = tf.child(local_pos_u)
    ar = ArchSpec(0.0, width, spring)
    mb = MeshBuilder(mat)
    x_prev = -ar.half_w
    y_prev = ar.y_at(x_prev)
    for s in range(1, segments + 1):
        x = -ar.half_w + 2.0 * ar.half_w * s / segments
        y = ar.y_at(x)
        dx, dy = x - x_prev, y - y_prev
        ln = math.hypot(dx, dy) or 1.0
        n_u = Vector((dy / ln, -dx / ln, 0.0))
        mb.quad(
            t.pt_b((x_prev, y_prev, 0.0)), t.pt_b((x, y, 0.0)),
            t.pt_b((x, y, -depth)), t.pt_b((x_prev, y_prev, -depth)),
            (x_prev * 0.25, 0.0), (x * 0.25, 0.0), (x * 0.25, depth * 0.25), (x_prev * 0.25, depth * 0.25),
            t.dir_b(n_u), smooth=True
        )
        x_prev, y_prev = x, y
    return mb.emit(name, col, False)


# ---------------------------------------------------------------------------
# Shared Architectural Parts (TajParts.cs + TajComplex helpers)
# ---------------------------------------------------------------------------
def build_chhatri(col, tf: UTransform, prefix: str, pos_u: tuple[float, float, float], base_r: float, col_h: float, dome_mat=None):
    if dome_mat is None:
        dome_mat = Mats.Marble
    t = tf.child(pos_u)
    add_prism(col, t, f"{prefix}_Plinth", regular_polygon(base_r * 1.18, 8, 22.5), 0.0, 0.55, Mats.Marble, False)
    add_prism(col, t, f"{prefix}_Step", regular_polygon(base_r * 1.08, 8, 22.5), 0.55, 0.30, Mats.Marble, False)
    for i in range(8):
        a = math.radians(22.5 + i * 45.0)
        c = (math.sin(a) * base_r * 0.86, 0.85, math.cos(a) * base_r * 0.86)
        add_cylinder(col, t, f"{prefix}_Col{i}", c, base_r * 0.075, base_r * 0.07, col_h, 8, Mats.Marble, False)
    add_prism(col, t, f"{prefix}_Entab", regular_polygon(base_r * 1.0, 8, 22.5), 0.85 + col_h, 0.33, Mats.Marble, False)
    add_prism(col, t, f"{prefix}_Cornice", regular_polygon(base_r * 1.07, 8, 22.5), 0.85 + col_h + 0.33, 0.16, Mats.Marble, False)
    dome_base = 0.85 + col_h + 0.49
    add_cylinder(col, t, f"{prefix}_DomeRing", (0, dome_base, 0), base_r * 0.94, base_r * 0.94, 0.22, 24, Mats.Marble, False)
    add_lathe(col, t, f"{prefix}_Dome", (0, dome_base + 0.2, 0), base_r * 0.82,
              lambda tv: base_r * 0.92 * (max(0.0, math.cos(tv * math.pi * 0.5)) ** 0.66), 24, 9, dome_mat, False, False, False, False, 2.5)
    dome_top = dome_base + 0.2 + base_r * 0.82
    add_cylinder(col, t, f"{prefix}_FinialRod", (0, dome_top - 0.15, 0), 0.10, 0.06, base_r * 0.5, 8, Mats.Gold, False)
    add_scaled_sphere(col, t, f"{prefix}_FinialBall", (0, dome_top + base_r * 0.5, 0), base_r * 0.11, Mats.Gold, 12, 8, (1, 1, 1))
    add_cylinder(col, t, f"{prefix}_FinialTip", (0, dome_top + base_r * 0.55, 0), 0.05, 0.0, base_r * 0.3, 8, Mats.Gold, False)


def build_great_finial(col, tf: UTransform, base_u: tuple[float, float, float], s: float = 1.0):
    t = tf.child(base_u)
    g = Mats.Gold
    add_cylinder(col, t, "GreatFinial_Base", (0, 0, 0), 1.7 * s, 1.35 * s, 0.7 * s, 16, g)
    add_scaled_sphere(col, t, "GreatFinial_LowerGlobe", (0, 1.55 * s, 0), 1.25 * s, g, 20, 12, (1, 1, 1))
    add_cylinder(col, t, "GreatFinial_Neck", (0, 2.6 * s, 0), 0.55 * s, 0.42 * s, 2.2 * s, 12, g)
    add_scaled_sphere(col, t, "GreatFinial_UpperGlobe", (0, 5.15 * s, 0), 0.8 * s, g, 20, 12, (1, 1, 1))
    add_cylinder(col, t, "GreatFinial_Collar", (0, 5.85 * s, 0), 0.35 * s, 0.55 * s, 0.4 * s, 12, g)
    add_lathe(col, t, "GreatFinial_Spire", (0, 6.2 * s, 0), 3.8 * s, lambda tv: 0.52 * s * (1.0 - tv * 0.85), 12, 6, g, False, True, False)
    add_scaled_sphere(col, t, "GreatFinial_Tip", (0, 10.1 * s, 0), 0.2 * s, g, 12, 8, (1, 1, 1))


def build_onion_dome(col, tf: UTransform, name: str, base_u: tuple[float, float, float], radius: float, height: float, mat):
    add_lathe(
        col, tf, name, base_u, height,
        lambda tv: radius * (1.0 + 0.22 * math.sin(tv * math.pi * 0.62)) * (max(0.0, math.cos(tv * math.pi * 0.5)) ** 0.78),
        40, 20, mat, False, False, False, False, 2.5
    )


def build_mini_finial(col, tf: UTransform, name: str, pos_u: tuple[float, float, float], s: float):
    px, py, pz = pos_u
    add_cylinder(col, tf, f"{name}_Rod", (px, py, pz), 0.18 * s, 0.10 * s, 1.4 * s, 8, Mats.Gold)
    add_scaled_sphere(col, tf, f"{name}_Ball", (px, py + 1.6 * s, pz), 0.36 * s, Mats.Gold, 10, 8, (1, 1, 1))
    add_cylinder(col, tf, f"{name}_Tip", (px, py + 1.8 * s, pz), 0.10 * s, 0.0, 0.9 * s, 8, Mats.Gold)


# ---------------------------------------------------------------------------
# Collection Builders (One .glb per Architectural Module)
# ---------------------------------------------------------------------------
def make_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def build_grounds() -> bpy.types.Collection:
    col = make_collection("Grounds")
    tf = UTransform()
    add_box(col, tf, "Ground", (0, -0.1, 0), (900, 0.2, 900), Mats.Grass, collider=True, uv_scale=0.14)
    add_box(col, tf, "River Terrace", (0, 0.35, 66), (170, 0.7, 30), Mats.Sandstone, collider=True)
    add_box(col, tf, "River Parapet", (0, 1.2, 80.4), (170, 1.6, 2.4), Mats.Sandstone, collider=True)
    for i in range(24):
        x = -80.0 + i * 7.0
        add_box(col, tf, f"River Merlon {i}", (x, 2.6, 80.4), (1.3, 1.3, 2.8), Mats.Sandstone, collider=False)
    add_box(col, tf, "Yamuna", (0, 0.02, 330), (900, 0.04, 500), Mats.Water, collider=False)
    return col


def build_garden_and_walls() -> bpy.types.Collection:
    col = make_collection("GardenWalls")
    tf = UTransform()
    g_south, g_north = -186.0, -52.0
    lawn_y = 0.17

    add_box(col, tf, "Garden Paving", (0, 0.025, (g_south + g_north) * 0.5), (124, 0.05, g_north - g_south), Mats.Sandstone, collider=False)
    lx0, lx1, lx2, lx3 = -51.0, -9.5, 9.5, 51.0
    lz0, lz1, lz2, lz3 = g_south + 7.0, -124.0, -116.0, g_north - 10.0
    for lname, x0, x1, z0, z1 in [
        ("Lawn SW", lx0, lx1, lz0, lz1), ("Lawn SE", lx2, lx3, lz0, lz1),
        ("Lawn NW", lx0, lx1, lz2, lz3), ("Lawn NE", lx2, lx3, lz2, lz3),
    ]:
        add_box(col, tf, lname, ((x0 + x1) * 0.5, lawn_y * 0.5, (z0 + z1) * 0.5), (x1 - x0, lawn_y, z1 - z0), Mats.Grass, collider=False)

    tank_z, tank_half = -120.0, 12.0
    add_box(col, tf, "Channel South", (0, 0.3, (-172.0 + tank_z - tank_half) * 0.5), (6.4, 0.04, tank_z - tank_half + 172.0), Mats.Water, collider=False)
    add_box(col, tf, "Channel North", (0, 0.3, (tank_z + tank_half - 60.0) * 0.5), (6.4, 0.04, -60.0 - (tank_z + tank_half)), Mats.Water, collider=False)
    add_box(col, tf, "Cross Tank", (0, 0.32, tank_z), (tank_half * 2.0, 0.04, tank_half * 2.0), Mats.Water, collider=False)

    for cname, x, z0, z1, w, h in [
        ("Coping S W", -3.6, -172.0, tank_z - tank_half, 0.7, 0.42),
        ("Coping S E", 3.6, -172.0, tank_z - tank_half, 0.7, 0.42),
        ("Coping N W", -3.6, tank_z + tank_half, -60.0, 0.7, 0.42),
        ("Coping N E", 3.6, tank_z + tank_half, -60.0, 0.7, 0.42),
        ("Tank Coping W", -tank_half - 0.5, tank_z - tank_half, tank_z + tank_half, 1.0, 0.46),
        ("Tank Coping E", tank_half + 0.5, tank_z - tank_half, tank_z + tank_half, 1.0, 0.46),
    ]:
        add_box(col, tf, cname, (x, h * 0.5, (z0 + z1) * 0.5), (w, h, z1 - z0), Mats.Sandstone, collider=True)
    for cname, z, x0, x1, d, h in [
        ("Tank Coping S", tank_z - tank_half - 0.5, -tank_half, tank_half, 1.0, 0.46),
        ("Tank Coping N", tank_z + tank_half + 0.5, -tank_half, tank_half, 1.0, 0.46),
    ]:
        add_box(col, tf, cname, ((x0 + x1) * 0.5, h * 0.5, z), (x1 - x0, h, d), Mats.Sandstone, collider=True)

    for fi, fz in enumerate((-150.0, tank_z, -88.0)):
        p = (0.0, 0.3, fz)
        add_cylinder(col, tf, f"FountainBasin_{fi}", p, 1.35, 1.35, 0.3, 20, Mats.Sandstone, collider=True)
        add_cylinder(col, tf, f"FountainRim_{fi}", (0.0, 0.6, fz), 1.45, 1.35, 0.1, 20, Mats.Sandstone)
        add_cylinder(col, tf, f"FountainWater_{fi}", (0.0, 0.58, fz), 1.2, 1.2, 0.04, 20, Mats.Water)
        add_cylinder(col, tf, f"FountainJet_{fi}", (0.0, 0.6, fz), 0.09, 0.05, 1.1, 8, Mats.Water)

    # Perimeter walls + merlons
    mid_z = (g_south + g_north) * 0.5 - 6.0
    wall_len = g_north - g_south + 12.0

    def build_wall(wname: str, center_u: tuple[float, float, float], size_u: tuple[float, float, float], along_z: bool):
        add_box(col, tf, wname, (center_u[0], center_u[1] + size_u[1] * 0.5, center_u[2]), size_u, Mats.Sandstone, collider=True)
        hx, hz = size_u[0] * 0.5, size_u[2] * 0.5
        span = hz if along_z else hx
        n = int((span * 2.0 - 2.0) // 3.2)
        for i in range(n + 1):
            tv = 0.0 if n == 0 else -span + 1.2 + (span * 2.0 - 2.4) * i / n
            p = (center_u[0], size_u[1] + 0.6, center_u[2] + tv) if along_z else (center_u[0] + tv, size_u[1] + 0.6, center_u[2])
            add_box(col, tf, f"{wname}_Merlon_{i}", p, (1.1, 1.2, 2.7), Mats.Sandstone, collider=False)

    build_wall("West Wall", (-63.2, 0.0, mid_z), (2.4, 9.0, wall_len), True)
    build_wall("East Wall", (63.2, 0.0, mid_z), (2.4, 9.0, wall_len), True)
    build_wall("South Wall W", (-40.2, 0.0, -193.2), (48.4, 9.0, 2.4), False)
    build_wall("South Wall E", (40.2, 0.0, -193.2), (48.4, 9.0, 2.4), False)

    # FIXED: Bastions translated properly to (bx, bz) instead of Unity's (0, 0)!
    for bi, (bx, bz) in enumerate([(-63.2, -193.2), (63.2, -193.2)]):
        add_prism(col, tf, f"Bastion_{bi}", regular_polygon(7.4, 8, 22.5, bx, bz), 0.0, 12.0, Mats.Sandstone, collider=True)
        add_prism(col, tf, f"BastionCap_{bi}", regular_polygon(8.0, 8, 22.5, bx, bz), 12.0, 0.5, Mats.Sandstone, collider=False)
        for i in range(8):
            a = math.radians(22.5 + i * 45.0)
            add_box(col, tf, f"BastionMerlon_{bi}_{i}", (bx + math.sin(a) * 7.4, 12.9, bz + math.cos(a) * 7.4), (1.2, 1.1, 1.2), Mats.Sandstone, collider=False)
        build_onion_dome(col, tf, f"BastionDome_{bi}", (bx, 12.5, bz), 5.4, 4.4, Mats.Sandstone)
        build_mini_finial(col, tf, f"BastionFinial_{bi}", (bx, 17.4, bz), 0.55)

    return col


def build_gate() -> bpy.types.Collection:
    col = make_collection("GreatGate")
    tf = UTransform()
    z = -192.0
    fz = z + 5.4
    bz = z - 5.4

    add_box(col, tf, "Gate Plinth", (0, 0.35, z), (36, 0.7, 14), Mats.Sandstone, collider=True)
    for s in range(2):
        d = 1.0 if s == 0 else -1.0
        edge = z + d * 7.0
        for i in range(1, 4):
            top = 0.7 - i * 0.175
            depth = i * 0.5
            add_box(col, tf, f"Gate Step {s}_{i}", (0, top * 0.5, edge + d * depth * 0.5), (13, top, depth), Mats.Sandstone, collider=True)

    def gate_facade(gtf: UTransform, tag: str):
        arch = ArchSpec(0.0, 8.0, 9.5)
        add_arch_wall(col, gtf, f"Gate Pishtaq {tag}", (0, 0, 0), 17.5, 25.0, 1.6, [arch], Mats.Sandstone, collider=True)
        add_arch_trim(col, gtf, f"Gate Pishtaq Trim {tag}", arch, 0.05, 0.55, Mats.Inlay, 0.4)
        add_box(col, gtf, f"Gate Frame L {tag}", (-8.5, 11, 0.5), (1.0, 22, 0.8), Mats.Marble, collider=False)
        add_box(col, gtf, f"Gate Frame R {tag}", (8.5, 11, 0.5), (1.0, 22, 0.8), Mats.Marble, collider=False)
        add_box(col, gtf, f"Gate Frame Top {tag}", (0, 22.3, 0.5), (18, 1.1, 0.8), Mats.Marble, collider=False)
        add_panel(col, gtf, f"Gate Medallion {tag}", (0, 23.6, 0.06), (3.4, 1.6), Mats.Inlay, 0.4)

    gate_facade(tf.child((0, 0.7, fz)), "Front")
    gate_facade(tf.child_euler((0, 0.7, bz), 0, 180, 0), "Back")

    add_box(col, tf, "Gate Tunnel L", (-4.9, 5.7, z), (1.2, 10, 11.2), Mats.Sandstone, collider=True)
    add_box(col, tf, "Gate Tunnel R", (4.9, 5.7, z), (1.2, 10, 11.2), Mats.Sandstone, collider=True)
    add_barrel_vault(col, tf, "Gate Vault", (0, 0.7, z + 6.6), 10.4, 9.6, 13.2, Mats.Sandstone, 28)

    add_box(col, tf, "Gate Wing W", (-13, 10.7, z), (9, 20, 11), Mats.Sandstone, collider=True)
    add_box(col, tf, "Gate Wing E", (13, 10.7, z), (9, 20, 11), Mats.Sandstone, collider=True)
    add_box(col, tf, "Gate Parapet", (0, 26.1, z), (35, 1.2, 12), Mats.Sandstone, collider=False)
    for i in range(11):
        add_box(col, tf, f"Gate Merlon {i}", (-15.0 + i * 3.0, 27.3, fz - 0.4), (1.1, 1.2, 2.2), Mats.Sandstone, collider=False)

    # FIXED: Gate turrets placed at (sx*14.6, 0.7, z+3.8) instead of (0, 0)!
    for ti, sx in enumerate((-1, 1)):
        tx, ty, tz = sx * 14.6, 0.7, z + 3.8
        add_prism(col, tf, f"Gate Turret {ti}", regular_polygon(2.9, 8, 22.5, tx, tz), ty, 21.0, Mats.Sandstone, collider=True)
        add_prism(col, tf, f"Gate Turret Cap {ti}", regular_polygon(3.2, 8, 22.5, tx, tz), ty + 21.0, 0.4, Mats.Marble, collider=False)
        build_chhatri(col, tf, f"Gate Chhatri {ti}", (tx, ty + 21.6, tz), 2.0, 1.8, Mats.Marble)
    return col


def build_mosque_module() -> bpy.types.Collection:
    """Single modular mosque centered at local origin facing +Z (inward when placed)."""
    col = make_collection("Mosque")
    tf = UTransform()
    add_box(col, tf, "Mosque Platform", (0, 0.7, -1), (30, 1.4, 24), Mats.Sandstone, collider=True)
    add_box(col, tf, "Mosque Platform Inlay", (0, 1.41, 10.8), (26, 0.05, 0.5), Mats.Inlay, collider=False)

    arches = [ArchSpec(0.0, 6.2, 6.4), ArchSpec(-8.0, 3.4, 5.1), ArchSpec(8.0, 3.4, 5.1)]
    add_arch_wall(col, tf, "Mosque Front", (0, 1.4, 5.2), 24, 11.5, 1.4, arches, Mats.Sandstone, collider=True)
    for i, ar in enumerate(arches):
        add_arch_trim(col, tf, f"Mosque Trim {i}", ar, 1.4, 0.4, Mats.Marble, 0.45)

    add_box(col, tf, "Mosque Back", (0, 7.15, -5.6), (24, 11.5, 1.0), Mats.Sandstone, collider=True)
    add_box(col, tf, "Mosque Side W", (-11.4, 7.15, 0), (1.0, 11.5, 11), Mats.Sandstone, collider=True)
    add_box(col, tf, "Mosque Side E", (11.4, 7.15, 0), (1.0, 11.5, 11), Mats.Sandstone, collider=True)
    add_box(col, tf, "Mosque Cornice", (0, 13.1, 0), (26, 0.9, 12.6), Mats.Marble, collider=False)
    for i in range(8):
        px = -11.2 + i * 3.2
        add_box(col, tf, f"Mosque Merlon F {i}", (px, 14.2, 6.1), (1.1, 1.1, 0.9), Mats.Sandstone, collider=False)
        add_box(col, tf, f"Mosque Merlon B {i}", (px, 14.2, -6.1), (1.1, 1.1, 0.9), Mats.Sandstone, collider=False)
    for d in (-1, 0, 1):
        p = (d * 7.6, 13.55, 0.0)
        r = 4.9 if d == 0 else 4.3
        dh = 7.4 if d == 0 else 6.6
        add_cylinder(col, tf, f"Mosque Drum {d}", p, r * 0.92, r * 0.92, 1.5, 32, Mats.Marble)
        build_onion_dome(col, tf, f"Mosque Dome {d}", (p[0], p[1] + 1.5, p[2]), r, dh, Mats.Marble)
        build_mini_finial(col, tf, f"Mosque Finial {d}", (p[0], p[1] + 1.5 + dh + 0.4, p[2]), 0.5)
    for sx in (-1, 1):
        build_chhatri(col, tf, f"Mosque Chhatri {sx}", (sx * 12.6, 13.4, 6.4), 1.8, 1.7, Mats.Marble)
    return col


def build_mausoleum_exterior() -> bpy.types.Collection:
    col = make_collection("MausoleumExterior")
    tf = UTransform()

    # Plinth + south stairs
    add_box(col, tf, "Plinth Base", (0, 0.25, 0), (102, 0.5, 102), Mats.Paving, collider=True)
    add_box(col, tf, "Plinth Body", (0, 1.1, 0), (100.8, 1.2, 100.8), Mats.Paving, collider=True)
    add_box(col, tf, "Plinth Lip", (0, 1.8, 0), (101.8, 0.2, 101.8), Mats.Marble, collider=True)
    add_box(col, tf, "Plinth Top", (0, 1.96, 0), (100, 0.08, 100), Mats.Paving, collider=True)
    for s in range(2):
        sz = -50.42 if s == 0 else 50.42
        add_box(col, tf, f"Plinth Inlay Z {s}", (0, 1.15, sz), (88, 0.5, 0.06), Mats.Inlay, collider=False)
        add_box(col, tf, f"Plinth Inlay X {s}", (sz, 1.15, 0), (0.06, 0.5, 88), Mats.Inlay, collider=False)
    for i in range(1, 12):
        top = 2.0 - i * 0.18
        depth = i * 0.55
        add_box(col, tf, f"South Step {i}", (0, top * 0.5, -50.0 - depth * 0.5), (24, top, depth), Mats.Paving, collider=True)

    faces = [
        ("South", (0, L.PLINTH_TOP, -L.FACADE_HALF), (0, 0, -1), L.FACADE_WIDTH, True),
        ("East", (L.FACADE_HALF, L.PLINTH_TOP, 0), (1, 0, 0), L.FACADE_WIDTH, True),
        ("North", (0, L.PLINTH_TOP, L.FACADE_HALF), (0, 0, 1), L.FACADE_WIDTH, True),
        ("West", (-L.FACADE_HALF, L.PLINTH_TOP, 0), (-1, 0, 0), L.FACADE_WIDTH, True),
        ("Chamfer NE", (22, L.PLINTH_TOP, 22), (1, 0, 1), L.CHAMFER_WIDTH, False),
        ("Chamfer SE", (22, L.PLINTH_TOP, -22), (1, 0, -1), L.CHAMFER_WIDTH, False),
        ("Chamfer SW", (-22, L.PLINTH_TOP, -22), (-1, 0, -1), L.CHAMFER_WIDTH, False),
        ("Chamfer NW", (-22, L.PLINTH_TOP, 22), (-1, 0, 1), L.CHAMFER_WIDTH, False),
    ]

    for fname, fpos, fdir, fw, long_face in faces:
        ftf = tf.child_look(fpos, fdir)
        if long_face:
            for s in (-1, 1):
                btf = ftf.child((11.375 * s, 0, 0))
                arches = [ArchSpec(0, 5.6, 4.8), ArchSpec(0, 5.6, 14.4, 12.0)]
                add_arch_wall(col, btf, f"{fname}_BayWall_{s}", (0, 0, 0), 9.25, L.WALL_HEIGHT, 1.0, arches, Mats.Marble, collider=True)
                for idx, ar in enumerate(arches):
                    add_arch_trim(col, btf, f"{fname}_BayTrim_{s}_{idx}", ar, 0.045, 0.34, Mats.Inlay, 0.45)
                    add_jali_panel(col, btf, f"{fname}_BayJali_{s}_{idx}", ar, -0.88, Mats.Jali, Mats.DarkMarble, block=True)
                add_box(col, btf, f"{fname}_BayBand_{s}", (0, 11.2, 0.05), (7.4, 0.42, 0.08), Mats.Band, collider=False)

            ca = [ArchSpec(0, 12.0, 10.0)]
            add_arch_wall(col, ftf, f"{fname}_PishtaqWall", (0, 0, 0), 13.5, L.WALL_HEIGHT, 1.0, ca, Mats.Marble, collider=True)
            add_arch_trim(col, ftf, f"{fname}_PishtaqTrim", ca[0], 0.05, 0.46, Mats.Inlay, 0.4)

            col_h = 20.8
            add_box(col, ftf, f"{fname}_FrameL", (-7.75, col_h * 0.5, 0.35), (1.1, col_h, 0.7), Mats.Marble, collider=False)
            add_box(col, ftf, f"{fname}_FrameR", (7.75, col_h * 0.5, 0.35), (1.1, col_h, 0.7), Mats.Marble, collider=False)
            add_box(col, ftf, f"{fname}_FrameTop", (0, col_h + 0.6, 0.35), (16.6, 1.2, 0.7), Mats.Marble, collider=False)
            add_box(col, ftf, f"{fname}_FrameInlayL", (-7.75, col_h * 0.5, 0.72), (0.2, col_h - 0.4, 0.05), Mats.Band, collider=False)
            add_box(col, ftf, f"{fname}_FrameInlayR", (7.75, col_h * 0.5, 0.72), (0.2, col_h - 0.4, 0.05), Mats.Band, collider=False)
            add_box(col, ftf, f"{fname}_PishtaqBand", (0, 23.0, 0.06), (15.2, 0.9, 0.09), Mats.Band, collider=False)
            add_panel(col, ftf, f"{fname}_Medallion", (0, 26.2, 0.06), (3.2, 1.7), Mats.Inlay, 0.4)
            add_box(col, ftf, f"{fname}_TopBand", (0, 29.3, 0.05), (30.2, 0.65, 0.08), Mats.Band, collider=False)

            z_cen = -1.0 - L.TUNNEL_DEPTH * 0.5
            add_box(col, ftf, f"{fname}_TunnelWallL", (-5.6, 5.0, z_cen), (0.8, 10.0, L.TUNNEL_DEPTH), Mats.Marble, collider=True)
            add_box(col, ftf, f"{fname}_TunnelWallR", (5.6, 5.0, z_cen), (0.8, 10.0, L.TUNNEL_DEPTH), Mats.Marble, collider=True)
            add_barrel_vault(col, ftf, f"{fname}_TunnelVault", (0, 0, -1.0), 10.4, 9.5, L.TUNNEL_DEPTH, Mats.Marble, 34)
        else:
            arches = [ArchSpec(0, 5.2, 4.8), ArchSpec(0, 5.2, 14.4, 12.0)]
            add_arch_wall(col, ftf, f"{fname}_Wall", (0, 0, 0), L.CHAMFER_WIDTH, L.WALL_HEIGHT, 1.0, arches, Mats.Marble, collider=True)
            for idx, ar in enumerate(arches):
                add_arch_trim(col, ftf, f"{fname}_Trim_{idx}", ar, 0.045, 0.32, Mats.Inlay, 0.45)
                add_jali_panel(col, ftf, f"{fname}_Jali_{idx}", ar, -0.88, Mats.Jali, Mats.DarkMarble, block=True)
            add_box(col, ftf, f"{fname}_Band", (0, 11.1, 0.05), (12.6, 0.4, 0.08), Mats.Band, collider=False)
            add_box(col, ftf, f"{fname}_TopBand", (0, 29.3, 0.05), (14.4, 0.6, 0.08), Mats.Band, collider=False)

        # Cornice & parapet
        add_box(col, ftf, f"{fname}_Cornice", (0, 32.6, 0.4), (fw + 1.2, 1.2, 1.4), Mats.Marble, collider=False)
        add_box(col, ftf, f"{fname}_CorniceInlay", (0, 32.6, 1.12), (fw + 0.8, 0.35, 0.06), Mats.Band, collider=False)
        add_box(col, ftf, f"{fname}_Parapet", (0, 34.1, -0.25), (fw - 0.4, 1.8, 0.5), Mats.Marble, collider=False)
        posts = 10 if long_face else 5
        span = fw - 4.0
        for i in range(posts):
            x = -span * 0.5 + span * i / (posts - 1)
            add_box(col, ftf, f"{fname}_Post_{i}", (x, 35.35, -0.25), (0.3, 0.9, 0.3), Mats.Marble, collider=False)
            add_box(col, ftf, f"{fname}_PostCap_{i}", (x, 35.85, -0.25), (0.46, 0.14, 0.46), Mats.Marble, collider=False)

    # Roof, drum, great dome, finial, roof chhatris
    roof_foot = [
        (-16, -28), (16, -28), (28, -16), (28, 16),
        (16, 28), (-16, 28), (-28, 16), (-28, -16),
    ]
    add_prism(col, tf, "Roof", roof_foot, L.WALL_TOP, 0.6, Mats.Marble, collider=False)
    add_cylinder(col, tf, "Drum", (0, 34.6, 0), 17.5, 17.2, 6.2, 64, Mats.Marble)
    add_cylinder(col, tf, "Drum Band Low", (0, 34.6, 0), 17.65, 17.65, 0.5, 64, Mats.Inlay)
    add_cylinder(col, tf, "Drum Band High", (0, 40.3, 0), 17.35, 17.35, 0.5, 64, Mats.Inlay)
    for i in range(16):
        a = i * math.pi * 2.0 / 16.0
        add_cylinder(col, tf, f"Drum Rib {i}", (math.sin(a) * 17.3, 34.9, math.cos(a) * 17.3), 0.3, 0.26, 5.6, 8, Mats.Marble)
    for i in range(8):
        a = (i + 0.5) * math.pi * 2.0 / 8.0
        dx, dz = math.sin(a), math.cos(a)
        add_panel(col, tf, f"Drum Niche {i}", (dx * 17.42, 37.7, dz * 17.42), (3.0, 4.2), Mats.DarkMarble, 0.35, (dx, 0, dz))

    add_cylinder(col, tf, "Dome Base Ring", (0, 40.5, 0), 17.85, 17.85, 0.8, 64, Mats.Marble)
    add_lathe(
        col, tf, "Great Dome", (0, 40.8, 0), L.DOME_HEIGHT,
        lambda tv: 17.0 * (1.0 + 0.32 * tv) * (max(0.0, math.cos(tv * math.pi * 0.5)) ** 0.84),
        72, 30, Mats.Marble, False, False, False
    )
    build_great_finial(col, tf, (0, 66.9, 0), 1.0)

    for sx in (-1, 1):
        for sz in (-1, 1):
            build_chhatri(col, tf, f"RoofChhatri_{sx}_{sz}", (17.5 * sx, L.ROOF_Y, 17.5 * sz), 3.0, 3.2, Mats.Marble)
    return col


def build_minaret_module() -> bpy.types.Collection:
    """Single upright minaret centered at (0,0,0) base; Godot instances 4x with 1.8 deg outward tilt."""
    col = make_collection("Minaret")
    tf = UTransform()
    add_prism(col, tf, "Minaret_OctBase", regular_polygon(4.1, 8, 22.5), 0.0, 2.3, Mats.Marble, collider=True)
    add_prism(col, tf, "Minaret_BaseMould", regular_polygon(4.25, 8, 22.5), 2.1, 0.22, Mats.Marble, collider=False)
    add_cylinder(col, tf, "Minaret_BaseBand", (0, 2.3, 0), 3.72, 3.72, 0.55, 24, Mats.Inlay, collider=False)

    y = 2.85
    shaft_h = [8.3, 7.4, 7.1, 3.1]
    balc_r = [3.85, 3.45, 3.05]
    r_bot = [2.55, 2.2, 1.9, 1.6]
    r_top = [2.2, 1.9, 1.62, 1.45]
    for i in range(4):
        add_cylinder(col, tf, f"Minaret_Shaft_{i+1}", (0, y, 0), r_bot[i], r_top[i], shaft_h[i], 28, Mats.Marble, collider=(i == 0))
        y += shaft_h[i]
        rmid = r_bot[i] + (r_top[i] - r_bot[i]) * 0.55 + 0.03
        add_cylinder(col, tf, f"Minaret_InlayRing_{i+1}", (0, y - shaft_h[i] * 0.55, 0), rmid, rmid, 0.55, 28, Mats.Inlay)
        if i < 3:
            add_cylinder(col, tf, f"Minaret_Balcony_{i+1}", (0, y, 0), balc_r[i], balc_r[i], 0.32, 28, Mats.Marble)
            add_cylinder(col, tf, f"Minaret_Railing_{i+1}", (0, y + 0.32, 0), balc_r[i] - 0.18, balc_r[i] - 0.18, 0.9, 28, Mats.Jali, False, False, 1.2)
            add_cylinder(col, tf, f"Minaret_RailTop_{i+1}", (0, y + 1.22, 0), balc_r[i], balc_r[i], 0.14, 28, Mats.Marble)
            y += 1.36
    build_chhatri(col, tf, "Minaret_Chhatri", (0, y + 0.1, 0), 2.2, 2.2, Mats.Marble)
    return col


def build_interior() -> bpy.types.Collection:
    col = make_collection("MausoleumInterior")
    tf = UTransform()
    floor_y = L.PLINTH_TOP
    hall_h = L.HALL_HEIGHT
    gal_h = L.GALLERY_HEIGHT
    wall_t = L.HALL_WALL_THICKNESS
    gal_y = floor_y + hall_h
    dome_y = 31.1
    a = L.HALL_APOTHEM
    side = 2.0 * a * math.tan(math.pi / 8.0)

    out_dirs = [
        Vector((0, 0, -1)),
        Vector((1, 0, -1)).normalized(),
        Vector((1, 0, 0)),
        Vector((1, 0, 1)).normalized(),
        Vector((0, 0, 1)),
        Vector((-1, 0, 1)).normalized(),
        Vector((-1, 0, 0)),
        Vector((-1, 0, -1)).normalized(),
    ]

    add_prism(col, tf, "Inlaid Floor", regular_polygon(L.HALL_RADIUS - 0.1, 8, 22.5), floor_y + 0.002, 0.012, Mats.Floor, collider=True)

    for i, outward in enumerate(out_dirs):
        card = (i & 1) == 0
        htf = tf.child_look((outward.x * a, floor_y, outward.z * a), (-outward.x, 0, -outward.z))
        ar = ArchSpec(0, 10.2, 9.5) if card else ArchSpec(0, 5.0, 5.2)
        add_arch_wall(col, htf, f"HallWall_{i}", (0, 0, 0), side, hall_h, wall_t, [ar], Mats.Marble, collider=True)
        add_arch_trim(col, htf, f"HallTrim_{i}", ar, 0.05, 0.42 if card else 0.32, Mats.Inlay, 0.45)
        add_box(col, htf, f"HallCorniceBand_{i}", (0, 21.35, 0.05), (side - 0.1, 0.5, 0.1), Mats.Band, collider=False)
        if card:
            add_box(col, htf, f"SpandrelBand_{i}", (0, 18.1, 0.05), (7.2, 0.26, 0.08), Mats.Band, collider=False)
            add_panel(col, htf, f"SpandrelInlay_{i}", (0, 19.45, 0.07), (5.0, 1.7), Mats.Inlay, 0.5)
        else:
            add_box(col, htf, f"DoorBand_{i}", (0, 9.55, 0.05), (8.6, 0.3, 0.08), Mats.Band, collider=False)
            add_panel(col, htf, f"WallInlayA_{i}", (0, 12.15, 0.07), (4.2, 2.2), Mats.Inlay, 0.5)
            add_panel(col, htf, f"WallInlayB_{i}", (0, 16.1, 0.07), (5.6, 3.0), Mats.Inlay, 0.5)
            add_box(col, htf, f"WallBandB_{i}", (0, 18.5, 0.05), (8.6, 0.3, 0.08), Mats.Band, collider=False)

        # Gallery
        gtf = tf.child_look((outward.x * a, gal_y, outward.z * a), (-outward.x, 0, -outward.z))
        garches = [ArchSpec(-3.35, 1.7, 2.3, 1.7), ArchSpec(0, 1.7, 2.3, 1.7), ArchSpec(3.35, 1.7, 2.3, 1.7)]
        add_arch_wall(col, gtf, f"GalleryWall_{i}", (0, 0, 0), side, gal_h, 0.8, garches, Mats.Marble, collider=False, arc_samples=24)
        for wi, gar in enumerate(garches):
            add_arch_trim(col, gtf, f"GalleryTrim_{i}_{wi}", gar, 0.04, 0.2, Mats.Inlay, 0.5)
            add_jali_arch_panel(col, gtf, f"GalleryJali_{i}_{wi}", gar, -0.3, Mats.Jali, 0.09, 1.3, 20, collider=False)
            add_box(col, gtf, f"GalleryGlow_{i}_{wi}", (gar.cx, (gar.top + gar.sill) * 0.5, -0.66), (2.6, 2.6, 0.1), Mats.Glow, collider=False)
        add_box(col, gtf, f"GalleryBand_{i}", (0, 5.6, 0.05), (side - 0.3, 0.4, 0.08), Mats.Band, collider=False)
        add_box(col, gtf, f"DomeSpringBand_{i}", (0, 6.75, 0.1), (side + 0.2, 0.45, 0.6), Mats.Band, collider=False)

    # Corner Chambers
    for i in (1, 3, 5, 7):
        outward = out_dirs[i]
        c = outward * (a + wall_t + 3.25)
        ctf = tf.child_look((c.x, floor_y, c.z), (-outward.x, 0, -outward.z))
        add_box(col, ctf, f"ChamberFloor_{i}", (0, 0.05, 0), (8, 0.1, 6.5), Mats.Floor, collider=True)
        add_box(col, ctf, f"ChamberBack_{i}", (0, 4.9, -3.05), (8, 9.8, 0.4), Mats.Marble, collider=True)
        add_box(col, ctf, f"ChamberLeft_{i}", (-3.8, 4.9, 0), (0.4, 9.8, 6.5), Mats.Marble, collider=True)
        add_box(col, ctf, f"ChamberRight_{i}", (3.8, 4.9, 0), (0.4, 9.8, 6.5), Mats.Marble, collider=True)
        add_box(col, ctf, f"ChamberCeiling_{i}", (0, 9.75, 0), (8.4, 0.3, 6.9), Mats.Marble, collider=False)
        add_box(col, ctf, f"ChamberBackBand_{i}", (0, 3.5, -2.83), (5.4, 0.4, 0.05), Mats.Band, collider=False)
        add_panel(col, ctf, f"ChamberBackInlay_{i}", (0, 6.1, -2.82), (3.8, 2.6), Mats.Inlay, 0.5)
        add_box(col, ctf, f"ChamberBackHigh_{i}", (0, 8.5, -2.83), (5.4, 0.35, 0.05), Mats.Band, collider=False)
        add_box(col, ctf, f"SideGrave_{i}", (0, 0.35, -0.8), (0.95, 0.5, 1.9), Mats.Marble, collider=True)
        add_box(col, ctf, f"GraveTop_{i}", (0, 0.63, -0.8), (0.72, 0.06, 1.7), Mats.Gold, collider=False)

    # Inner Dome
    add_lathe(col, tf, "Inner Dome", (0, dome_y, 0), 14.0,
              lambda tv: 14.4 * (max(0.0, math.cos(tv * math.pi * 0.5)) ** 0.72),
              64, 24, Mats.Marble, inward=True, cap_bottom=False, cap_top=False, collider=False, uv_tile=3.5)
    add_cylinder(col, tf, "Dome Boss", (0, 44.55, 0), 0.75, 0.55, 0.25, 16, Mats.Gold)

    # Jali Screen
    add_prism(col, tf, "Screen Step", regular_polygon(5.9, 8, 22.5), floor_y + 0.014, 0.18, Mats.Floor, collider=True)
    base_y = floor_y + 0.194
    apothem = 4.9
    s_side = 2.0 * apothem * math.tan(math.pi / 8.0)
    posts = regular_polygon(apothem / math.cos(math.pi / 8.0), 8, 22.5)
    for pi, (px, pz) in enumerate(posts):
        add_box(col, tf, f"ScreenPost_{pi}", (px, base_y + 1.75, pz), (0.22, 3.5, 0.22), Mats.Marble, collider=True)
        add_box(col, tf, f"ScreenPostCap_{pi}", (px, base_y + 3.56, pz), (0.36, 0.12, 0.36), Mats.Marble, collider=False)
        add_scaled_sphere(col, tf, f"ScreenFinial_{pi}", (px, base_y + 3.72, pz), 0.11, Mats.Gold, 12, 8, (1, 1, 1))

    screen_arch = ArchSpec(0, 3.0, 0.95)
    for i, outward in enumerate(out_dirs):
        stf = tf.child_look((outward.x * apothem, base_y, outward.z * apothem), (-outward.x, 0, -outward.z))
        add_box(col, stf, f"ScreenBaseRail_{i}", (0, 0.09, 0.02), (s_side + 0.1, 0.18, 0.24), Mats.Marble, collider=False)
        add_box(col, stf, f"ScreenTopRail_{i}", (0, 3.26, 0.02), (s_side + 0.1, 0.18, 0.28), Mats.Marble, collider=False)
        if i == 0:
            add_arch_trim(col, stf, "ScreenGateTrim", screen_arch, 0.03, 0.22, Mats.Inlay, 0.45)
        else:
            add_jali_arch_panel(col, stf, f"ScreenJali_{i}", screen_arch, 0.02, Mats.Jali, 0.09, 1.5, 28, collider=True)
            add_arch_trim(col, stf, f"ScreenTrim_{i}", screen_arch, 0.055, 0.16, Mats.Inlay, 0.5)

    # Cenotaphs
    add_box(col, tf, "Cenotaph Platform", (-0.55, base_y + 0.1, 0), (6.4, 0.2, 3.6), Mats.Marble, collider=True)
    add_box(col, tf, "Cenotaph Platform Inlay", (-0.55, base_y + 0.205, 0), (6.0, 0.015, 3.2), Mats.Inlay, collider=False)

    def build_cenotaph(cname: str, pos_u: tuple[float, float, float], w: float, l: float):
        ctf = tf.child(pos_u)
        y = 0.0
        add_box(col, ctf, f"{cname}_Base", (0, y + 0.07, 0), (w + 0.5, 0.14, l + 0.5), Mats.Marble, collider=True)
        y += 0.14
        add_box(col, ctf, f"{cname}_Lower", (0, y + 0.16, 0), (w + 0.15, 0.32, l + 0.15), Mats.Marble, collider=True)
        y += 0.32
        add_box(col, ctf, f"{cname}_GoldBand", (0, y + 0.03, 0), (w + 0.21, 0.06, l + 0.21), Mats.Gold, collider=False)
        add_box(col, ctf, f"{cname}_Upper", (0, y + 0.24, 0), (w * 0.9, 0.4, l * 0.9), Mats.Marble, collider=True)
        y += 0.44
        add_box(col, ctf, f"{cname}_TopSlab", (0, y + 0.08, 0), (w * 0.72, 0.16, l * 0.72), Mats.Inlay, collider=False)
        y += 0.16
        add_box(col, ctf, f"{cname}_HeadCrest", (0, y + 0.12, l * 0.3), (w * 0.34, 0.24, 0.16), Mats.Gold, collider=False)

    build_cenotaph("Cenotaph_Mumtaz", (0.9, base_y + 0.2, 0.0), 1.5, 2.5)
    build_cenotaph("Cenotaph_ShahJahan", (-2.05, base_y + 0.2, 0.0), 1.7, 2.9)

    # Hanging Lamp
    add_cylinder(col, tf, "Lamp Chain", (0, 16.9, 0), 0.045, 0.045, 27.6, 6, Mats.Gold, False, False)
    add_lathe(col, tf, "Hanging Lamp", (0, 15.05, 0), 1.65,
              lambda tv: 0.92 * (max(0.0, math.sin(tv * math.pi)) ** 0.55) + 0.07, 20, 10, Mats.Lantern, False, False, False)
    add_scaled_sphere(col, tf, "Lamp Core", (0, 15.95, 0), 0.42, Mats.Glow, 14, 8, (1, 1, 1))
    return col


def build_cypress_module() -> bpy.types.Collection:
    col = make_collection("Cypress")
    tf = UTransform()
    add_cylinder(col, tf, "Cypress_Stem", (0, 0, 0), 0.18, 0.14, 1.6, 6, Mats.Bark)
    add_lathe(col, tf, "Cypress_Foliage", (0, 0.9, 0), 7.2,
              lambda tv: 1.55 * (max(0.0, min(1.0, 1.0 - tv)) ** 0.72), 10, 8, Mats.LeafDark, False, True, False, False, 2.0)
    return col


def build_fruit_tree_module() -> bpy.types.Collection:
    col = make_collection("FruitTree")
    tf = UTransform()
    add_cylinder(col, tf, "Tree_Trunk", (0, 0, 0), 0.28, 0.2, 2.6, 7, Mats.Bark)
    add_scaled_sphere(col, tf, "Tree_Canopy", (0, 3.9, 0), 2.2, Mats.LeafLight, 12, 8, (1.0, 0.82, 1.0))
    return col


def export_collection_glb(col: bpy.types.Collection, filename: str) -> str:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in col.objects:
        obj.select_set(True)
    out_path = os.path.join(OUT_MODELS_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )
    print(f"EXPORTED GLB: {out_path} ({len(col.objects)} objects)")
    return out_path


def main() -> None:
    os.makedirs(OUT_MODELS_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    Mats.init()

    modules = [
        (build_grounds(), "taj_grounds.glb"),
        (build_garden_and_walls(), "taj_garden_walls.glb"),
        (build_gate(), "taj_gate.glb"),
        (build_mosque_module(), "taj_mosque.glb"),
        (build_mausoleum_exterior(), "taj_mausoleum_exterior.glb"),
        (build_minaret_module(), "taj_minaret.glb"),
        (build_interior(), "taj_mausoleum_interior.glb"),
        (build_cypress_module(), "taj_cypress.glb"),
        (build_fruit_tree_module(), "taj_fruit_tree.glb"),
    ]

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print(f"SAVED BLEND: {BLEND_OUT}")

    for col, glb_name in modules:
        export_collection_glb(col, glb_name)


if __name__ == "__main__":
    main()
