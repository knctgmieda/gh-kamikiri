"""幾何の自己診断（Rhino の中で tools\\rhino_build.py から呼ぶ）．

確かめること
  - 板の体積の合計が，理論の体積（箱の殻など）と一致する（すき間も重なりもない）
  - 板どうしに重なりが残らない
  - 外形の寸法が手計算と一致する
  - 配置で部材がシートからはみ出さず，重ならない．DXF に正しく書ける
"""
import os
import tempfile

import Rhino.Geometry as rg

from kamikiri import dxf, geom, nest, sheet

TOL = 0.001
_fails = []
_log = print


def check(name, ok, detail=""):
    _log("  {:3s} {} {}".format("OK" if ok else "NG", name, detail))
    if not ok:
        _fails.append(name)


def box(x0, y0, z0, x1, y1, z1):
    return rg.Brep.CreateFromBox(rg.BoundingBox(rg.Point3d(x0, y0, z0), rg.Point3d(x1, y1, z1)))


def faces_as_surfaces(brep):
    return [brep.Faces[i].DuplicateFace(False) for i in range(brep.Faces.Count)]


def total_volume(boards):
    return sum(geom.volume(b.slab) for b in boards)


def dims(b):
    """板の外形の面積最小の長方形の寸法（長い方，短い方）．"""
    flat = b.flat()[0]
    ok, pl = flat.TryGetPolyline()
    pts = [(p.X, p.Y) for p in pl] if ok else [(flat.PointAt(t).X, flat.PointAt(t).Y) for t in flat.DivideByCount(100, True)]
    a, w, h, _, _ = nest.min_rect(pts)
    return round(w, 3), round(h, 3)


def msgs(res):
    for lv, m in res.messages:
        _log("     [{}] {}".format(lv, m))


def run(log):
    global _log
    _log = log
    del _fails[:]

    # ---- 1. ボリューム（箱 100×60×40，板厚 2，水平の板が勝つ）
    log("1. volume box 100x60x40, t=2")
    rb = geom.make_boards([box(0, 0, 0, 100, 60, 40)], t=2.0, tol=TOL)
    msgs(rb)
    check("6 boards (volume)", len(rb.boards) == 6 and all(b.kind == "volume" for b in rb.boards))
    rj = geom.make_joints(rb.boards, tol=TOL)
    msgs(rj)
    V = total_volume(rj.boards)
    check("shell volume 46464", abs(V - 46464) < 0.05, "V={:.4f}".format(V))
    check("no overlap", not rj.overlaps)
    d = sorted(dims(b) for b in rj.boards)
    check("dims", d == sorted([(100, 60)] * 2 + [(100, 36)] * 2 + [(56, 36)] * 2), str(d))
    vol_boards = rj.boards

    # 縮尺：実寸 10000×6000×4000 を 1/100 で
    rs = geom.make_joints(geom.make_boards([box(0, 0, 0, 10000, 6000, 4000)], t=2.0, scale=100, tol=TOL).boards, tol=TOL)
    check("scale 1/100 gives same volume", abs(total_volume(rs.boards) - 46464) < 0.05,
          "V={:.4f}".format(total_volume(rs.boards)))

    # rule=wall：鉛直の板が勝つ．床と屋根は (100-4)×(60-4)
    rw = geom.make_joints(rb.boards, rule="wall", tol=TOL)
    d = sorted(dims(b) for b in rw.boards)
    check("rule=wall dims", d == sorted([(96, 56)] * 2 + [(100, 40)] * 2 + [(56, 40)] * 2), str(d))

    # ---- 2. 面（同じ箱の 6 面，板厚を面の中心に付ける）：角は t/2 ずつ広げてふさぐ
    log("2. surfaces of the box, side=center")
    rb2 = geom.make_boards(faces_as_surfaces(box(0, 0, 0, 100, 60, 40)), t=2.0, side="center", tol=TOL)
    msgs(rb2)
    check("6 boards (surface)", len(rb2.boards) == 6 and all(b.kind == "surface" for b in rb2.boards))
    rj2 = geom.make_joints(rb2.boards, tol=TOL)
    msgs(rj2)
    V = total_volume(rj2.boards)
    check("shell volume 49616 (102x62x42 - 98x58x38)", abs(V - 49616) < 0.05, "V={:.4f}".format(V))
    check("no overlap", not rj2.overlaps)
    d = sorted(dims(b) for b in rj2.boards)
    check("dims", d == sorted([(102, 62)] * 2 + [(102, 38)] * 2 + [(58, 38)] * 2), str(d))

    # ---- 3. 入隅のある L 形のボリューム：入隅の角を t だけ広げてふさぐ
    log("3. L-shaped volume (reflex corner)")
    pts = [rg.Point3d(x, y, 0) for x, y in [(0, 0), (100, 0), (100, 60), (40, 60), (40, 100), (0, 100), (0, 0)]]
    ext = rg.Extrusion.Create(rg.PolylineCurve(pts), 40.0, True).ToBrep()
    if ext.GetBoundingBox(True).Min.Z < -1:
        ext = rg.Extrusion.Create(rg.PolylineCurve(pts), -40.0, True).ToBrep()
    rj3 = geom.make_joints(geom.make_boards([ext], t=2.0, tol=TOL).boards, tol=TOL)
    msgs(rj3)
    V = total_volume(rj3.boards)
    check("8 boards", len(rj3.boards) == 8, str(len(rj3.boards)))
    check("shell volume 58624", abs(V - 58624) < 0.05, "V={:.4f}".format(V))
    check("no overlap", not rj3.overlaps)

    # ---- 4. 板厚つきのソリッドの十字：相欠きと分割
    log("4. crossing solids")
    A = box(0, 49, 0, 100, 51, 40)
    B = box(49, 0, 0, 51, 100, 40)
    rb4 = geom.make_boards([A, B], tol=TOL)
    check("2 boards (solid, t=2)", len(rb4.boards) == 2 and all(b.kind == "solid" and abs(b.t - 2) < 1e-9
                                                                 for b in rb4.boards))
    rh = geom.make_joints(rb4.boards, cross_mode="halve", clr=0.1, tol=TOL)
    msgs(rh)
    V = total_volume(rh.boards)
    check("halve: 2 boards", len(rh.boards) == 2)
    check("halve: volume 16000 - 2*2.1*2*20", abs(V - 15832) < 0.05, "V={:.4f}".format(V))
    check("halve: no overlap", not rh.overlaps)
    check("halve: 8-vertex outlines", all(len(geom.polygon(b.curves[0], TOL) or []) == 8 for b in rh.boards))
    rsp = geom.make_joints(rb4.boards, cross_mode="split", tol=TOL)
    V = total_volume(rsp.boards)
    check("split: 3 boards", len(rsp.boards) == 3, str([b.name for b in rsp.boards]))
    check("split: volume 16000 - 160", abs(V - 15840) < 0.05, "V={:.4f}".format(V))
    check("split: counted as split", rsp.counts["split"] == 1 and rsp.counts["butt"] == 0, str(rsp.counts))

    # ---- 5. ほぞ（箱のボリューム，幅 5，すき間 0.1）
    log("5. tabs on volume box")
    rt = geom.make_joints(rb.boards, tabs=True, tw=5.0, clr=0.1, tol=TOL)
    msgs(rt)
    V = total_volume(rt.boards)
    # ほぞ 40 個．1 個につき突起 5×2×2=20 を足し，縁に開く切り欠き 5.1×2.05×2=20.91 を引く
    check("tabs: 40 tabs", rt.counts["tab"] == 40, str(rt.counts))
    check("tabs: volume 46464 - 40*0.91", abs(V - (46464 - 40 * 0.91)) < 0.05, "V={:.4f}".format(V))
    check("tabs: no overlap", not rt.overlaps)
    check("tabs: 6 boards", len(rt.boards) == 6)

    # ---- 7. 板厚の違う板：床と屋根 5 mm，壁 3 mm（面，中心に板厚）
    log("7. mixed thickness: floor/roof 5, walls 3 (surfaces, center)")
    srfs = faces_as_surfaces(box(0, 0, 0, 100, 60, 40))
    ts = [5.0 if abs(s.Faces[0].NormalAt(0.5, 0.5).Z) > 0.9 else 3.0 for s in srfs]
    rb7 = geom.make_boards(srfs, t=ts, side="center", tol=TOL)
    msgs(rb7)
    rj7 = geom.make_joints(rb7.boards, tol=TOL)
    msgs(rj7)
    V = total_volume(rj7.boards)
    # 外形 103×63×45（壁の半分 1.5，床・屋根の半分 2.5 だけ外へ）から内側 97×57×35 を引く
    check("volume 103*63*45 - 97*57*35 = 98490", abs(V - 98490) < 0.05, "V={:.4f}".format(V))
    check("no overlap", not rj7.overlaps)
    d = sorted((dims(b), b.t) for b in rj7.boards)
    exp = sorted([((103, 63), 5.0)] * 2 + [((103, 35), 3.0)] * 2 + [((57, 35), 3.0)] * 2)
    check("dims and thickness", d == exp, str(d))
    # ほぞの幅の既定は厚い方の板厚 × 2.5：床と壁の接合は 12.5，壁どうしは 7.5
    rt7 = geom.make_joints(rb7.boards, tabs=True, clr=0.1, tol=TOL)
    msgs(rt7)
    check("auto tab width: no overlap", not rt7.overlaps and rt7.counts["tab"] > 0, str(rt7.counts))
    # 床と長い壁：重なりの長さ 103 → int(103 // (4*12.5)) = 2 個．短い壁 63 → 1 個．壁どうし 45 → 1 個（45 // 30）
    check("auto tab width: count 2*(2+2+1+1) + 4*1 = 16", rt7.counts["tab"] == 16, str(rt7.counts["tab"]))
    lay7, _ = sheet.make_layout(rj7.boards, W=300, H=200)
    check("layout: one sheet per thickness", sorted(s.t for s in lay7.sheets) == [3.0, 5.0],
          str([(s.t, len(s.items)) for s in lay7.sheets]))

    # ---- 6. 窓（四角と丸）のある面，配置，DXF
    log("6. wall with openings, layout, dxf")
    P = rg.Plane(rg.Point3d(0, 0, 0), rg.Vector3d(1, 0, 0), rg.Vector3d(0, 0, 1))      # XZ 平面

    def rect(x0, y0, x1, y1):
        q = [P.PointAt(x0, y0), P.PointAt(x1, y0), P.PointAt(x1, y1), P.PointAt(x0, y1), P.PointAt(x0, y0)]
        return rg.PolylineCurve(q)

    circ = rg.ArcCurve(rg.Circle(rg.Plane(P.PointAt(75, 20), P.ZAxis), 5.0))
    wall = rg.Brep.CreatePlanarBreps([rect(0, 0, 100, 40), rect(10, 15, 30, 25), circ], TOL)[0]
    rb6 = geom.make_boards([wall], t=3.0, tol=TOL)
    rj6 = geom.make_joints(rb6.boards, tol=TOL)
    b6 = rj6.boards[0]
    check("wall: 1 board with 2 holes", len(rj6.boards) == 1 and len(b6.curves) == 3)
    V = total_volume(rj6.boards)
    import math
    Vexp = (100 * 40 - 20 * 10 - math.pi * 25) * 3
    check("wall: volume", abs(V - Vexp) < 0.05, "V={:.4f} exp={:.4f}".format(V, Vexp))

    allb = vol_boards + rj2.boards + rj6.boards + rt.boards
    lay, big = sheet.make_layout(allb, W=300, H=200, margin=5, gap=3)
    ok_in, ok_ov = True, True
    for s in lay.sheets:
        fb = s.frame().GetBoundingBox(True)
        boxes = []
        for name, crvs in s.items:
            bb = crvs[0].GetBoundingBox(True)
            if bb.Min.X < fb.Min.X + 5 - 1e-6 or bb.Min.Y < fb.Min.Y + 5 - 1e-6 or \
                    bb.Max.X > fb.Max.X - 5 + 1e-6 or bb.Max.Y > fb.Max.Y - 5 + 1e-6:
                ok_in = False
            boxes.append(bb)
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a.Min.X < b.Max.X + 3 - 1e-6 and b.Min.X < a.Max.X + 3 - 1e-6 and \
                        a.Min.Y < b.Max.Y + 3 - 1e-6 and b.Min.Y < a.Max.Y + 3 - 1e-6:
                    ok_ov = False
    nitems = sum(len(s.items) for s in lay.sheets)
    check("layout: all placed", nitems == len(allb) and not big, "{} / {}, sheets {}, too big {}".format(
        nitems, len(allb), len(lay.sheets), big))
    check("layout: inside sheets", ok_in)
    check("layout: no overlap", ok_ov)
    check("layout: separate sheets per thickness", all(len(set(round(b.t, 3) for b in allb if b.name in
                                                              [n for n, _ in s.items])) >= 1 for s in lay.sheets)
          and sorted(set(s.t for s in lay.sheets)) == [2.0, 3.0])

    folder = tempfile.mkdtemp(prefix="kamikiri_")
    paths, _ = sheet.export_dxf(lay, folder, "test", frame=True)
    ncurves = sum(len(c) for s in lay.sheets for _, c in s.items)
    nents, ncirc, ok_dim = 0, 0, False
    for p in paths:
        ents, layers = dxf.read(p)
        nents += len([e for e in ents if e["layer"] == "CUT"])
        ncirc += len([e for e in ents if e["type"] == "circle"])
    # 窓の板（t=3）のシートで，外周が 100×40 であること
    s3 = [s for s in lay.sheets if s.t == 3.0][0]
    ents, _ = dxf.read(paths[s3.index])
    polys = [e for e in ents if e["type"] == "poly" and e["layer"] == "CUT"]
    big_poly = max(polys, key=lambda e: (max(p[0] for p in e["pts"]) - min(p[0] for p in e["pts"])) *
                   (max(p[1] for p in e["pts"]) - min(p[1] for p in e["pts"])))
    w = max(p[0] for p in big_poly["pts"]) - min(p[0] for p in big_poly["pts"])
    h = max(p[1] for p in big_poly["pts"]) - min(p[1] for p in big_poly["pts"])
    ok_dim = sorted([round(w, 3), round(h, 3)]) == [40.0, 100.0]
    check("dxf: one entity per curve", nents == ncurves, "{} entities / {} curves, {} files".format(
        nents, ncurves, len(paths)))
    check("dxf: round window as CIRCLE", ncirc == 1)
    check("dxf: outline 100 x 40", ok_dim, "{:.3f} x {:.3f}".format(w, h))
    log("  dxf folder:", folder)

    # ---- 8. 切り込み線：板への割り当て，切り詰め，描いた面を上にして並べる，DXF の色
    log("8. score lines")
    P8 = rg.Plane(rg.Point3d(0, 0, 0), rg.Vector3d(1, 0, 0), rg.Vector3d(0, 0, 1))
    P8b = rg.Plane(rg.Point3d(0, 200, 0), rg.Vector3d(1, 0, 0), rg.Vector3d(0, 0, 1))

    def wall_on(pl):
        q = [pl.PointAt(x, y) for x, y in [(0, 0), (100, 0), (100, 40), (0, 40), (0, 0)]]
        return rg.Brep.CreatePlanarBreps([rg.PolylineCurve(q)], TOL)[0]

    walls = [wall_on(P8), wall_on(P8b)]
    base = geom.make_boards(walls, t=3.0, tol=TOL).boards

    def face_plane(b, s):
        pl = rg.Plane(b.plane)
        if s < 0:
            pl.Flip()
        pl.Origin = geom.padd(pl.Origin, pl.ZAxis, b.t / 2.0)
        return pl

    def tri(pl):      # 描いた面から見て反時計回りの三角形
        q = [pl.PointAt(u, v) for u, v in [(-15, -10), (-5, -10), (-15, 0), (-15, -10)]]
        return rg.PolylineCurve(q)

    scs = [tri(face_plane(base[0], +1)), tri(face_plane(base[1], -1)),
           rg.LineCurve(P8.PointAt(-10, 20), P8.PointAt(110, 20)),        # 中心面の上．板からはみ出す
           rg.LineCurve(rg.Point3d(0, 100, 0), rg.Point3d(10, 100, 0))]    # どの板の上にもない
    r8 = geom.make_boards(walls, t=3.0, tol=TOL, scores=scs)
    msgs(r8)
    b0, b1 = r8.boards
    lens = sorted(round(c.GetLength(), 6) for c in b0.scores)
    check("scores assigned (2 on wall 1, 1 on wall 2), line clipped to 100", len(b0.scores) == 2 and len(b1.scores) == 1
          and abs(max(lens) - 100) < 1e-6, "lens={}".format(lens))
    check("drawn face goes up: wall 1 +1, wall 2 -1", (b0.score_up, b1.score_up) == (1, -1))
    check("warning for a line on no board", any("どの板の上にもない" in m for _, m in r8.messages))
    lay8, _ = sheet.make_layout(r8.boards, W=300, H=200)
    orient = []
    for s in lay8.sheets:
        for scs_ in s.scores:
            for c in scs_:
                if c.IsClosed:
                    orient.append(str(c.ClosedCurveOrientation(rg.Plane.WorldXY)))
    check("not mirrored: triangles stay counter-clockwise seen from above", orient == ["CounterClockwise"] * 2,
          str(orient))
    # 納まりで欠かれた部分の線は除く：箱の 6 面（中心）の短い壁 x=0 に，全幅の線
    sw = faces_as_surfaces(box(0, 0, 0, 100, 60, 40))
    line = rg.LineCurve(rg.Point3d(0, -1, 20), rg.Point3d(0, 61, 20))
    rb9 = geom.make_boards(sw, t=2.0, side="center", tol=TOL, scores=[line])
    rj9 = geom.make_joints(rb9.boards, tol=TOL)
    got = [round(c.GetLength(), 6) for b in rj9.boards for c in b.scores]
    check("score clipped by joints: 62 -> 58", got == [58.0], str(got))
    # 窓をまたぐ線（中点が穴の中）も壁の線になり，窓の両側の 2 本に分かれる
    q = [P8.PointAt(x, y) for x, y in [(0, 0), (100, 0), (100, 40), (0, 40), (0, 0)]]
    h = [P8.PointAt(x, y) for x, y in [(30, 10), (70, 10), (70, 30), (30, 30), (30, 10)]]
    win = rg.Brep.CreatePlanarBreps([rg.PolylineCurve(q), rg.PolylineCurve(h)], TOL)[0]
    r10 = geom.make_boards([win], t=3.0, tol=TOL, scores=[rg.LineCurve(P8.PointAt(0, 20), P8.PointAt(100, 20))])
    got = sorted(round(c.GetLength(), 6) for b in r10.boards for c in b.scores)
    check("line across a window: 2 pieces of 30", got == [30.0, 30.0] and not r10.messages, str(got))
    folder8 = tempfile.mkdtemp(prefix="kamikiri_sc_")
    p8, aci8 = sheet.export_dxf(lay8, folder8, "sc", cut_color=(0, 255, 0), score_color=(255, 0, 255))
    ents = [e for p in p8 for e in dxf.read(p)[0]]
    nsc = len([e for e in ents if e["layer"] == "SCORE" and e.get("color") == 6])
    ncut = len([e for e in ents if e["layer"] == "CUT" and e.get("color") == 3])
    check("dxf colors: CUT green(3), SCORE magenta(6)", aci8["CUT"] == 3 and aci8["SCORE"] == 6 and nsc == 3 and ncut == 2,
          "SCORE {} CUT {}".format(nsc, ncut))

    # ---- 9. 残った重なりの扱い
    log("9. residual overlaps")
    # 斜めの屋根（4 寸勾配）の下に，上端が屋根の中心の線に合う壁：屋根が勝つ．細い残りは警告しない
    roof = rg.Brep.CreatePlanarBreps([rg.PolylineCurve([rg.Point3d(*p) for p in
                                      [(-10, -10, 36), (110, -10, 36), (110, 30, 52), (-10, 30, 52), (-10, -10, 36)]])], TOL)[0]
    wall = rg.Brep.CreatePlanarBreps([rg.PolylineCurve([rg.Point3d(*p) for p in
                                      [(0, 0, 0), (100, 0, 0), (100, 0, 40), (0, 0, 40), (0, 0, 0)]])], TOL)[0]
    r11 = geom.make_joints(geom.make_boards([roof, wall], t=2.0, tol=TOL).boards, prio=[1, 0], tol=TOL)
    msgs(r11)
    warn = [m for lv, m in r11.messages if lv == "warning"]
    check("thin residual under a sloped roof: no warning", not warn, str(warn))
    # 板厚 3 の床の端が，高さ 2.1 の梁に半端に入る：床は梁の面で板厚の全体を切る（重なりは残らない）
    beam = rg.Brep.CreatePlanarBreps([rg.PolylineCurve([rg.Point3d(*p) for p in
                                      [(0, 0, 0), (100, 0, 0), (100, 0, 2.1), (0, 0, 2.1), (0, 0, 0)]])], TOL)[0]
    floor = rg.Brep.CreatePlanarBreps([rg.PolylineCurve([rg.Point3d(*p) for p in
                                       [(0, 0, 1.05), (100, 0, 1.05), (100, 50, 1.05), (0, 50, 1.05), (0, 0, 1.05)]])], TOL)[0]
    r12 = geom.make_joints(geom.make_boards([beam, floor], t=3.0, tol=TOL).boards, prio=[1, 0], tol=TOL)
    msgs(r12)
    fl = [b for b in r12.boards if abs(b.plane.ZAxis.Z) > 0.99]
    y0 = fl[0].slab.GetBoundingBox(True).Min.Y if fl else None
    check("floor thicker than the beam: cut through at the beam face y = 1.5, no warning",
          y0 is not None and abs(y0 - 1.5) < 1e-6 and not [m for lv, m in r12.messages if lv == "warning"], str(y0))
    # 切妻の棟：2 枚の屋根が棟の辺を共有する（板厚 7）．斜めに欠かれた先の切れ端を捨て，重なりを残さない
    ridge = [rg.Brep.CreatePlanarBreps([rg.PolylineCurve([rg.Point3d(*p) for p in pts + [pts[0]]])], TOL)[0] for pts in
             ([(-10, -10, 36), (110, -10, 36), (110, 30, 52), (-10, 30, 52)],
              [(-10, 30, 52), (110, 30, 52), (110, 70, 36), (-10, 70, 36)])]
    r13 = geom.make_joints(geom.make_boards(ridge, t=7.0, tol=TOL).boards, tol=TOL)
    msgs(r13)
    check("gable ridge (t = 7): 2 boards, no warning",
          len(r13.boards) == 2 and not [m for lv, m in r13.messages if lv == "warning"], str(len(r13.boards)))

    log("selftest:", "OK" if not _fails else "NG " + ", ".join(_fails))
    return not _fails
