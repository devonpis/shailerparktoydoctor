#!/usr/bin/env python3
"""Make a 3D-printable bevel gear (binary STL) from caliper measurements.

Built for a pair of identical 12-tooth bevel gears whose shafts meet at 45 deg,
so each gear's pitch cone half-angle is 22.5 deg. Layout, bottom to top:

  z = 0 .. HEEL_Z       short straight-ish base: tip/root grow from the bottom
                        measurements to the heel measurements
  z = HEEL_Z            heel: the widest point, where the teeth are largest
  z = HEEL_Z .. TOP_Z   bevel teeth: every tooth shrinks in proportion towards
                        the cone apex (a true bevel, so two copies roll together)

The tooth shape at the heel is an involute on the back cone (Tredgold's
approximation), squeezed into the gear's plane. The bore is a square through
hole. Only numpy is needed.

Usage:
    python3 scripts/3dprint/make_gear.py OUT.stl [--hole 2.45] [--backlash 0.1]
    python3 scripts/3dprint/make_gear.py --check-pair   # do two copies mesh?
"""
import argparse
import math
import struct
from collections import Counter

import numpy as np

# ---- Gear spec (mm, degrees) -------------------------------------------------
TEETH = 12
SHAFT_ANGLE = 45.0            # angle between the two gears' shafts
PRESSURE_ANGLE = 20.0
BOTTOM_TIP_D, BOTTOM_ROOT_D = 12.0, 8.0   # at z = 0
HEEL_Z = 2.0
HEEL_TIP_D, HEEL_ROOT_D = 12.75, 8.75     # at z = HEEL_Z (widest; tip 12.7-12.8)
ADDENDUM = 1.0                # tooth height above the pitch line at the heel (module 1)
TOP_Z = 5.0
HOLE_SHAPE = "square"         # "square" or "round"
HOLE_SIZE = 2.45              # square side, or round diameter
BACKLASH = 0.1                # tooth thinning at the heel pitch circle

FLANK_POINTS = 16
TIP_POINTS = 4
ROOT_POINTS = 6

# ---- Derived bevel geometry --------------------------------------------------
DELTA = math.radians(SHAFT_ANGLE / 2)           # pitch cone half-angle (equal gears)
# heel tip_d = d + 2*addendum*cos(delta); the pitch diameter d sets the tooth
# spacing (MODULE = d / TEETH), the addendum sets how tall the teeth stand
MODULE = (HEEL_TIP_D - 2 * ADDENDUM * math.cos(DELTA)) / TEETH
RP = MODULE * TEETH / 2                          # heel pitch radius
APEX_H = RP / math.tan(DELTA)                    # apex height above the heel
APEX_Z = HEEL_Z + APEX_H


def involute(a):
    return math.tan(a) - a


def heel_tooth(backlash):
    """One tooth pitch of the heel outline as (radius, angle), angle increasing."""
    alpha = math.radians(PRESSURE_ANGLE)
    cosd = math.cos(DELTA)
    # virtual spur gear on the back cone
    rv = RP / cosd
    rbv = rv * math.cos(alpha)
    ha = (HEEL_TIP_D / 2 - RP) / cosd
    hf = (RP - HEEL_ROOT_D / 2) / cosd
    rva, rvf = rv + ha, rv - hf
    psi_p = (math.pi * MODULE / 2 - backlash) / 2 / rv

    def half(rho):                       # half tooth angle on the virtual gear
        rho = max(rho, rbv)
        return psi_p + involute(alpha) - involute(math.acos(rbv / rho))

    def to_real(rho, a):                 # back cone -> gear plane
        return RP + (rho - rv) * cosd, a * rv / RP

    if half(rva) * rva < 0.1:
        raise SystemExit("teeth come to a point: tip diameter too big")

    flank = []                           # (rho, half-angle), root -> tip
    if rvf < rbv:
        flank.append((rvf, half(rbv) + 0.03))   # near-radial below base circle
    for rho in np.linspace(max(rvf, rbv), rva, FLANK_POINTS):
        flank.append((float(rho), half(rho)))
    flank = [to_real(rho, a) for rho, a in flank]

    pitch = 2 * math.pi / TEETH
    rf = HEEL_ROOT_D / 2
    pts = [(rf, float(a)) for a in
           np.linspace(-pitch / 2, -flank[0][1], ROOT_POINTS // 2 + 1)[:-1]]
    pts += [(r, -a) for r, a in flank]
    h_tip = flank[-1][1]
    pts += [(flank[-1][0], float(a)) for a in np.linspace(-h_tip, h_tip, TIP_POINTS + 2)[1:-1]]
    pts += [(r, a) for r, a in reversed(flank)]
    pts += [(rf, float(a)) for a in
            np.linspace(flank[0][1], pitch / 2, ROOT_POINTS // 2 + 1)[1:-1]]
    return pts


def heel_ring(backlash):
    pitch = 2 * math.pi / TEETH
    tooth = heel_tooth(backlash)
    ang = np.array([a + k * pitch for k in range(TEETH) for _, a in tooth])
    rad = np.array([r for _ in range(TEETH) for r, _ in tooth])
    return ang, rad


def section(z, ang, r_heel):
    """Outline radii at height z (angles are the same at every height)."""
    if z >= HEEL_Z:
        return r_heel * (APEX_Z - z) / APEX_H          # shrink towards the apex
    t = z / HEEL_Z
    tip = (BOTTOM_TIP_D + t * (HEEL_TIP_D - BOTTOM_TIP_D)) / 2
    root = (BOTTOM_ROOT_D + t * (HEEL_ROOT_D - BOTTOM_ROOT_D)) / 2
    u = (r_heel - HEEL_ROOT_D / 2) / ((HEEL_TIP_D - HEEL_ROOT_D) / 2)
    return root + u * (tip - root)


def hole_radius(angle, size):
    if HOLE_SHAPE == "round":
        return size / 2
    return (size / 2) / max(abs(math.cos(angle)), abs(math.sin(angle)))


def build(hole_size, backlash):
    ang, r_heel = heel_ring(backlash)
    # straight lines between these sections are exact (linear base, and the
    # bevel part is a ruled surface through the apex)
    rings = []
    for z in (0.0, HEEL_Z, TOP_Z):
        rad = section(z, ang, r_heel)
        rings.append(np.stack([rad * np.cos(ang), rad * np.sin(ang), np.full_like(rad, z)], 1))

    wrap = lambda a: (a + math.pi) % (2 * math.pi) - math.pi
    corners = [math.pi / 4 + k * math.pi / 2 for k in range(4)] if HOLE_SHAPE == "square" else []
    in_ang = np.sort(np.concatenate([wrap(ang), wrap(np.array(corners))]))
    in_ang = in_ang[np.concatenate([[True], np.diff(in_ang) > 1e-9])]
    in_r = np.array([hole_radius(a, hole_size) for a in in_ang])
    inner = lambda z: np.stack([in_r * np.cos(in_ang), in_r * np.sin(in_ang), np.full_like(in_r, z)], 1)

    tris = []
    n_out, n_in = len(ang), len(in_ang)
    for A, B in zip(rings, rings[1:]):                       # outer walls
        for i in range(n_out):
            j = (i + 1) % n_out
            tris += [(A[i], A[j], B[j]), (A[i], B[j], B[i])]
    I0, I1 = inner(0.0), inner(TOP_Z)                        # hole walls
    for i in range(n_in):
        j = (i + 1) % n_in
        tris += [(I0[i], I1[j], I0[j]), (I0[i], I1[i], I1[j])]

    def cap(O, I, top):                                      # zip outline to hole
        oa = np.arctan2(O[:, 1], O[:, 0])
        o0 = int(np.argmin(oa))
        o_idx = [(o0 + k) % n_out for k in range(n_out)] + [o0]
        i_idx = list(range(n_in)) + [0]
        oa_un = np.unwrap(oa[o_idx])
        ia_un = np.unwrap(in_ang[i_idx])
        ia_un += 2 * math.pi * round((oa_un[0] - ia_un[0]) / (2 * math.pi))
        p = q = 0
        out = []
        while p < n_out or q < n_in:
            if q >= n_in or (p < n_out and oa_un[p + 1] <= ia_un[q + 1]):
                tri = (O[o_idx[p]], O[o_idx[p + 1]], I[i_idx[q]])
                p += 1
            else:
                tri = (O[o_idx[p]], I[i_idx[q + 1]], I[i_idx[q]])
                q += 1
            out.append(tri if top else (tri[0], tri[2], tri[1]))
        return out

    tris += cap(rings[-1], I1, True)
    tris += cap(rings[0], I0, False)
    return tris


def check_mesh(tris):
    """Every edge used once each way (watertight) and the enclosed volume."""
    key = lambda v: tuple(np.round(v, 6))
    edges = Counter()
    vol = 0.0
    for a, b, c in tris:
        for u, v in ((a, b), (b, c), (c, a)):
            edges[(key(u), key(v))] += 1
        vol += np.dot(a, np.cross(b, c)) / 6
    bad = sum(1 for (u, v), n in edges.items() if n != 1 or edges.get((v, u)) != 1)
    return bad, vol


def write_stl(path, tris):
    with open(path, "wb") as f:
        f.write(b"toy bevel gear".ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            n = np.cross(b - a, c - a)
            ln = np.linalg.norm(n)
            f.write(struct.pack("<12fH", *(n / ln if ln else n), *a, *b, *c, 0))


def check_pair(backlash):
    """Turn two copies together at SHAFT_ANGLE; report the worst overlap.

    Positive overlap = teeth collide (mm). Negative = the smallest gap.
    """
    ang, r_heel = heel_ring(backlash)
    zs = np.linspace(0, TOP_Z, 26)
    # dense surface points of gear B, in its own frame
    pts = []
    for z in zs:
        rad = section(z, ang, r_heel)
        pts.append(np.stack([rad * np.cos(ang), rad * np.sin(ang), np.full_like(rad, z)], 1))
    pts = np.concatenate(pts)
    apex = np.array([0, 0, APEX_Z])
    s = math.radians(SHAFT_ANGLE)
    tilt = np.array([[1, 0, 0], [0, math.cos(s), -math.sin(s)], [0, math.sin(s), math.cos(s)]])
    rz = lambda t: np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
    pitch = 2 * math.pi / TEETH
    period = 2 * math.pi

    def overlap(phiA, phiB):
        P = (pts @ rz(phiB).T - apex) @ tilt.T + apex      # gear B in world
        P = P @ rz(-phiA).T                                # into gear A's frame
        z = P[:, 2]
        m = (z >= 0) & (z <= TOP_Z)
        P = P[m]
        if not len(P):
            return -1.0
        r = np.hypot(P[:, 0], P[:, 1])
        th = np.arctan2(P[:, 1], P[:, 0])
        # gear A outline radius at each point's height and angle;
        # section() is linear in the heel radius: r = a(z) * r_heel + b(z)
        rh = np.interp(th, ang, r_heel, period=period)
        z = P[:, 2]
        t = np.clip(z / HEEL_Z, 0, 1)
        tip = (BOTTOM_TIP_D + t * (HEEL_TIP_D - BOTTOM_TIP_D)) / 2
        root = (BOTTOM_ROOT_D + t * (HEEL_ROOT_D - BOTTOM_ROOT_D)) / 2
        a_lo = (tip - root) / ((HEEL_TIP_D - HEEL_ROOT_D) / 2)
        ra = np.where(z >= HEEL_Z, rh * (APEX_Z - z) / APEX_H,
                      root + (rh - HEEL_ROOT_D / 2) * a_lo)
        return float(np.max(ra - r))

    best = None
    steps = np.linspace(0, pitch, 7, endpoint=False)
    for sign in (1, -1):
        for phase in np.linspace(0, pitch, 24, endpoint=False):
            worst = max(overlap(p, sign * p + phase) for p in steps)
            if best is None or worst < best[0]:
                best = (worst, sign, phase)
    worst, sign, phase = best
    # refine the phase
    for phase in np.linspace(phase - pitch / 24, phase + pitch / 24, 13):
        w = max(overlap(p, sign * p + phase) for p in np.linspace(0, pitch, 15, endpoint=False))
        if w < worst:
            worst = w
    return worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?")
    ap.add_argument("--hole", type=float, default=HOLE_SIZE, help="hole size, mm")
    ap.add_argument("--backlash", type=float, default=BACKLASH,
                    help="tooth thinning at the heel pitch circle, mm")
    ap.add_argument("--check-pair", action="store_true",
                    help="check two copies mesh at the shaft angle")
    args = ap.parse_args()
    top_tip, top_root = (d * (APEX_Z - TOP_Z) / APEX_H for d in (HEEL_TIP_D, HEEL_ROOT_D))
    print(f"module {MODULE:.3f}, pitch cone {math.degrees(DELTA):.1f} deg, "
          f"apex {APEX_Z:.2f} mm above the bottom, top face tip {top_tip:.2f} / root {top_root:.2f}")
    if args.check_pair:
        w = check_pair(args.backlash)
        print(f"pair at {SHAFT_ANGLE:g} deg: worst overlap {w:+.3f} mm "
              f"({'teeth collide' if w > 0 else 'clear'})")
    if args.out:
        tris = build(args.hole, args.backlash)
        bad, vol = check_mesh(tris)
        write_stl(args.out, tris)
        print(f"{args.out}: {len(tris)} triangles, volume {vol:.1f} mm^3, "
              f"{'watertight' if bad == 0 else f'{bad} BAD EDGES'}")


if __name__ == "__main__":
    main()
