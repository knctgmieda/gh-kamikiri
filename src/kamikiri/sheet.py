"""板をシートに並べ，DXF に書き出す（Rhino 側の処理）．計算の本体は nest と dxf．"""
import math
import os

import Rhino.Geometry as rg

from . import dxf, nest
from kamikiri.i18n import T


class Sheet:
    """1 枚のシート．origin はシートの左下（Rhino の上で並べる位置）．
    items は [(板の名前, 外形の曲線のリスト)]，scores は items と同じ順の切り込み線の曲線のリスト．"""

    def __init__(self, index, t, W, H, origin):
        self.index, self.t, self.W, self.H, self.origin = index, t, W, H, origin
        self.items = []
        self.scores = []

    def frame(self):
        o = self.origin
        pts = [rg.Point3d(o.X, o.Y, o.Z), rg.Point3d(o.X + self.W, o.Y, o.Z),
               rg.Point3d(o.X + self.W, o.Y + self.H, o.Z), rg.Point3d(o.X, o.Y + self.H, o.Z)]
        return rg.PolylineCurve(pts + [pts[0]])

    def used_area(self):
        a = 0.0
        for _, crvs in self.items:
            mp = rg.AreaMassProperties.Compute(crvs[0])
            a += abs(mp.Area) if mp else 0.0
            for h in crvs[1:]:
                mp = rg.AreaMassProperties.Compute(h)
                a -= abs(mp.Area) if mp else 0.0
        return a


class Layout:
    def __init__(self, sheets, W, H):
        self.sheets, self.W, self.H = sheets, W, H

    def __repr__(self):
        return T("KK Layout（シート {} 枚）", "KK Layout ({} sheet(s))").format(len(self.sheets))

    def ToString(self):
        return self.__repr__()


def _outline_points(crv, n=200):
    ok, pl = crv.TryGetPolyline()
    if ok:
        return [(p.X, p.Y) for p in pl]
    ts = crv.DivideByCount(n, True)
    return [(crv.PointAt(t).X, crv.PointAt(t).Y) for t in ts]


def make_layout(boards, W=594.0, H=420.0, margin=5.0, gap=3.0, rot=True, origin=None, spacing=None):
    """板を板厚ごとにシートへ並べる．戻り値 (Layout, too_big, messages)．

    シートは origin から X 方向に並べる（板厚ごとに行を変える）．
    """
    if origin is None:
        origin = rg.Point3d(0, 0, 0)
    spacing = spacing if spacing is not None else 0.1 * max(W, H)
    groups = {}
    for b in boards:
        groups.setdefault(round(b.t, 3), []).append(b)
    sheets, too_big = [], []
    row = 0
    for t in sorted(groups):
        items, place = [], {}
        for k, b in enumerate(groups[t]):
            flat = b.flat()
            fsc = b.flat_scores()
            a, w, h, xm, ym = nest.min_rect(_outline_points(flat[0]))
            # 面積最小の長方形を軸にそろえ，左下を原点に
            xf = rg.Transform.Translation(-xm, -ym, 0) * rg.Transform.Rotation(-a, rg.Vector3d.ZAxis, rg.Point3d.Origin)
            for c in flat + fsc:
                c.Transform(xf)
            place[k] = (b.name, flat, w, h, fsc)
            items.append((k, w, h))
        packed, big = nest.pack(items, W, H, margin, gap, rot)
        too_big += [T("{}（{:.1f} × {:.1f}）", "{} ({:.1f} x {:.1f})").format(place[k][0], place[k][2], place[k][3]) for k in big]
        for col, sh in enumerate(packed):
            o = rg.Point3d(origin.X + col * (W + spacing), origin.Y - row * (H + spacing), origin.Z)
            s = Sheet(len(sheets), t, W, H, o)
            for k, x, y, r in sh:
                name, flat, w, h, fsc = place[k]
                xf = rg.Transform.Translation(o.X + x, o.Y + y, o.Z)
                if r:       # 90° 回す：[0,w]×[0,h] → [0,h]×[0,w]
                    xf = xf * rg.Transform.Translation(h, 0, 0) * rg.Transform.Rotation(math.pi / 2, rg.Vector3d.ZAxis,
                                                                                      rg.Point3d.Origin)

                def moved(cs):
                    out = []
                    for c in cs:
                        d = c.DuplicateCurve()
                        d.Transform(xf)
                        out.append(d)
                    return out

                s.items.append((name, moved(flat)))
                s.scores.append(moved(fsc))
            sheets.append(s)
        if packed:
            row += 1
    return Layout(sheets, W, H), too_big


def curve_entities(c, origin, tol=0.01, layer="CUT", color=None):
    """曲線を DXF の図形にする（円は CIRCLE，ほかは折れ線．曲線は tol で折れ線に近似）．"""
    ox, oy = origin.X, origin.Y
    ok, circ = c.TryGetCircle(tol)
    if ok and c.IsClosed:
        return [{"type": "circle", "layer": layer, "c": (circ.Center.X - ox, circ.Center.Y - oy), "r": circ.Radius,
                 "color": color}]
    ok, pl = c.TryGetPolyline()
    if not ok:
        pc = c.ToPolyline(tol, math.radians(5), 0, 0)
        ok, pl = pc.TryGetPolyline()
    pts = [(p.X - ox, p.Y - oy) for p in pl]
    closed = c.IsClosed
    if closed and len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < 1e-9 and abs(pts[0][1] - pts[-1][1]) < 1e-9:
        pts = pts[:-1]
    return [{"type": "poly", "layer": layer, "pts": pts, "closed": closed, "color": color}]


def export_dxf(layout, folder, name="kamikiri", frame=False, tol=0.01, cut_color=(255, 0, 0), score_color=(0, 0, 255)):
    """シートごとに DXF を書く．戻り値は (書いたファイルのパスのリスト, {レイヤ: 色番号})．

    切断線はレイヤ CUT，切り込み線はレイヤ SCORE，シートの外枠（frame）はレイヤ SHEET．
    色は (r, g, b) で与え，いちばん近い DXF の色番号にして，レイヤと図形の両方に書く．
    """
    if not os.path.isdir(folder):
        os.makedirs(folder)
    aci = {"CUT": dxf.nearest_aci(cut_color), "SCORE": dxf.nearest_aci(score_color), "SHEET": 8}
    paths = []
    for s in layout.sheets:
        ents = []
        for _, crvs in s.items:
            for c in crvs:
                ents.extend(curve_entities(c, s.origin, tol, "CUT", aci["CUT"]))
        for scs in s.scores:
            for c in scs:
                ents.extend(curve_entities(c, s.origin, tol, "SCORE", aci["SCORE"]))
        if frame:
            ents.extend(curve_entities(s.frame(), s.origin, tol, "SHEET", aci["SHEET"]))
        fn = "{}_{:02d}_t{:g}mm.dxf".format(name, s.index + 1, s.t)
        paths.append(dxf.write(os.path.join(folder, fn), ents, aci))
    return paths, aci
