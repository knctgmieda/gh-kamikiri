"""3D モデルから板を取り出し，納まり（突き付け，相欠き，ほぞ）を付ける．Rhino の中で使う．

板は「中心面（plane）と板厚（t）の立体（slab）」で表す．
  1. make_boards：入力を板にする．面・ボリュームでは，角がふさがるよう接する辺ごとに外形を広げる
  2. make_joints：板どうしの重なりを優先順位で解く（突き付け）．交差は分割か相欠き．ほぞとほぞ穴を付ける
最後に，板の立体を中心面で切って外形（外周と穴）を求める．外形から作り直した立体を返すので，
返す立体はそのまま「切り出す板」である．
"""
import math

import Rhino.Geometry as rg
from kamikiri.i18n import T

PAR = 0.02          # 平行・直交の判定（法線の内積の許容差．約 1.1°）
OVER_MIN = 0.01     # 残った重なりの平均の断面積 [mm²]．これより細い（0.1 mm 角未満）ものは警告しない
TAB_RATIO = 2.5     # ほぞの幅の既定：板厚の倍数
TAB_MIN = 3.0       # ほぞの幅の既定の最小 [mm]
THICKNESSES = [1.0, 2.0, 3.0, 5.0, 7.0]     # 市販のスチレンボードの厚さ [mm]（選択肢に使う）


# ---------------------------------------------------------------- ベクトルの補助
def dot(a, b):
    return a.X * b.X + a.Y * b.Y + a.Z * b.Z


def cross(a, b):
    return rg.Vector3d.CrossProduct(a, b)


def unit(v):
    v = rg.Vector3d(v)
    v.Unitize()
    return v


def vsub(p, q):
    return rg.Vector3d(p.X - q.X, p.Y - q.Y, p.Z - q.Z)


def padd(p, v, s=1.0):
    return rg.Point3d(p.X + v.X * s, p.Y + v.Y * s, p.Z + v.Z * s)


def volume(b):
    try:
        mp = rg.VolumeMassProperties.Compute(b)
        return abs(mp.Volume) if mp is not None else 0.0
    except Exception:
        return 0.0


def curve_area(c):
    mp = rg.AreaMassProperties.Compute(c)
    return (abs(mp.Area), mp.Centroid) if mp is not None else (0.0, c.PointAtStart)


def bb_overlap(a, b, tol):
    return not (a.Max.X < b.Min.X - tol or b.Max.X < a.Min.X - tol or a.Max.Y < b.Min.Y - tol or
                b.Max.Y < a.Min.Y - tol or a.Max.Z < b.Min.Z - tol or b.Max.Z < a.Min.Z - tol)


def board_plane(origin, normal):
    """法線 normal の平面．X 軸は水平（水平な板では世界の X），Y 軸は X 軸と法線に直交（鉛直な板では上向き）．"""
    n = unit(normal)
    if abs(n.Z) > 1 - 1e-6:
        x = rg.Vector3d(1, 0, 0)
    else:
        x = unit(cross(rg.Vector3d(0, 0, 1), n))
    y = cross(n, x)
    return rg.Plane(origin, x, y)


# ---------------------------------------------------------------- 板
class Board:
    """1 枚の板．

    name：名前．plane：板厚の中心の面（Z 軸 = 板の法線）．t：板厚．kind：surface / solid / volume．
    src：入力の番号．curves：中心面の上の外形（先頭が外周，残りが穴）．slab：板の立体．
    scores：切り込み線（中心面の上の曲線）．score_up：切り込み線を描いた面（+1：法線の側，-1：反対側）．
            並べるときはこの面を上にする（レーザーは上から彫るため）．
    """

    def __init__(self, name, plane, t, kind, src):
        self.name = name
        self.plane = plane
        self.t = t
        self.kind = kind
        self.src = src
        self.curves = []
        self.slab = None
        self.scores = []
        self.score_up = 1
        # make_boards の中だけで使う（基準の面 = 入力の面）
        self.ref_n = None           # 基準の面の法線
        self.ref_off = 0.0          # 中心面 = 基準の面 + ref_off × ref_n
        self.ref_poly = None        # 基準の面の外周（多角形の頂点．多角形でなければ None）
        self.ref_outer = None       # 基準の面の外周の曲線
        self.ref_holes = []

    def __repr__(self):
        return "KK Board {} (t={:g}, {})".format(self.name, self.t, self.kind)

    def ToString(self):         # GH のパネルに出る文字列
        return self.__repr__()

    def copy(self, name=None):
        b = Board(name or self.name, rg.Plane(self.plane), self.t, self.kind, self.src)
        b.curves = [c.DuplicateCurve() for c in self.curves]
        b.slab = self.slab.DuplicateBrep() if self.slab is not None else None
        b.scores = [c.DuplicateCurve() for c in self.scores]
        b.score_up = self.score_up
        return b

    @property
    def area(self):
        return curve_area(self.curves[0])[0] if self.curves else 0.0

    def center(self):
        return curve_area(self.curves[0])[1] if self.curves else self.plane.Origin

    def tag(self):
        """名前の TextDot（板の表面の上）．"""
        return rg.TextDot(self.name, padd(self.center(), self.plane.ZAxis, self.t / 2.0))

    def _flat_xf(self):
        """板を XY 平面に移す変換．切り込み線を描いた面（score_up の側）が上（+Z）を向く．裏返しても鏡像にはならない．"""
        pl = rg.Plane(self.plane)
        if self.score_up < 0:
            pl.Flip()
        return rg.Transform.PlaneToPlane(pl, rg.Plane.WorldXY)

    def _apply(self, curves):
        xf = self._flat_xf()
        out = []
        for c in curves:
            d = c.DuplicateCurve()
            d.Transform(xf)
            out.append(d)
        return out

    def flat(self):
        """外形を XY 平面に移した曲線．"""
        return self._apply(self.curves)

    def flat_scores(self):
        """切り込み線を XY 平面に移した曲線（flat と同じ変換）．"""
        return self._apply(self.scores)

    def score_preview(self):
        """切り込み線を，描いた面の上に置いた曲線（確認用）．"""
        v = self.plane.ZAxis * (self.score_up * self.t / 2.0)
        return translated(self.scores, v)


class Result:
    def __init__(self):
        self.boards = []
        self.messages = []          # (level, text)
        self.info = []

    def warn(self, text):
        self.messages.append(("warning", text))

    def remark(self, text):
        self.messages.append(("remark", text))


# ---------------------------------------------------------------- 入力の変換
def to_brep(g):
    """Rhino の形状を Brep にする．使えない形状は理由を添えて ValueError．"""
    if g is None:
        return None
    if isinstance(g, rg.Brep):
        return g.DuplicateBrep()
    if isinstance(g, rg.Mesh):
        raise ValueError(T("メッシュは使えない．Rhino で NURBS の面かソリッドにしてから入れる（例：MeshToNURB，または元のモデルを使う）", "Meshes are not supported. Convert them to NURBS surfaces or solids in Rhino first (e.g. MeshToNURB), or use the original model"))
    if isinstance(g, rg.Curve):
        raise ValueError(T("曲線は使えない．閉じた曲線は Boundary Surfaces（GH）や PlanarSrf（Rhino）で面にしてから入れる", "Curves are not supported. Turn closed curves into surfaces first with Boundary Surfaces (GH) or PlanarSrf (Rhino)"))
    if isinstance(g, rg.BoundingBox):
        return g.ToBrep()
    if isinstance(g, rg.Box):
        return g.ToBrep()
    if isinstance(g, rg.Extrusion):
        return g.ToBrep(True)
    if isinstance(g, rg.Surface):
        return rg.Brep.CreateFromSurface(g)
    if isinstance(g, rg.GeometryBase):
        b = rg.Brep.TryConvertBrep(g)
        if b is not None:
            return b
    raise ValueError(T("使えない形状（{}）．面，ポリサーフェス，ソリッドを入れる", "Unsupported geometry ({}). Input surfaces, polysurfaces or solids").format(type(g).__name__))


class _Face:
    def __init__(self, n, origin, outer, holes, area):
        self.n, self.origin, self.outer, self.holes, self.area = n, origin, outer, holes, area


def face_info(face, tol):
    """平面の面の外向きの法線，外周，穴，面積．平面でなければ None．"""
    ok, pl = face.TryGetPlane(tol)
    if not ok:
        return None
    n = rg.Vector3d(pl.ZAxis)
    if face.OrientationIsReversed:
        n.Reverse()
    outer, holes = None, []
    for lp in face.Loops:
        c = lp.To3dCurve()
        if c is None:
            continue
        if lp.LoopType == rg.BrepLoopType.Outer:
            outer = c
        else:
            holes.append(c)
    if outer is None:
        return None
    dup = face.DuplicateFace(False)
    mp = rg.AreaMassProperties.Compute(dup)
    return _Face(unit(n), outer.PointAtStart, outer, holes, abs(mp.Area) if mp else 0.0)


def polygon(crv, tol):
    """閉曲線が多角形なら頂点のリスト（閉じない．一直線に並ぶ頂点は除く），そうでなければ None．"""
    ok, pl = crv.TryGetPolyline()
    if ok:
        pts = list(pl)
    else:
        segs = crv.DuplicateSegments()
        if not segs or not all(s.IsLinear(tol) for s in segs):
            return None
        pts = [s.PointAtStart for s in segs] + [segs[-1].PointAtEnd]
    if pts[0].DistanceTo(pts[-1]) < tol:
        pts = pts[:-1]
    # 一直線に並ぶ点と重なる点を除く
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            ab, bc = vsub(b, a), vsub(c, b)
            if ab.Length < tol or bc.Length < tol or cross(ab, bc).Length < tol * max(ab.Length, bc.Length) * 1e-3 + 1e-12:
                if ab.Length < tol or bc.Length < tol or dot(ab, bc) > 0:
                    del pts[i]
                    changed = True
                    break
    return pts if len(pts) >= 3 else None


def in_plane_dims(crv, n):
    pl = board_plane(crv.PointAtStart, n)
    d = crv.DuplicateCurve()
    d.Transform(rg.Transform.PlaneToPlane(pl, rg.Plane.WorldXY))
    bb = d.GetBoundingBox(True)
    return bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y


def slab_info(brep, tol):
    """閉じた Brep が板（厚さが一定の柱状）なら (最大の面, 厚さ)，そうでなければ None．

    条件：最大の面と向かい合う平行な面があり，面積が等しく，体積 = 面積 × 間隔，
    かつ間隔が面の短い方の寸法の 1/4 以下（立方体や角柱を板とみなさないため）．
    """
    faces = []
    for f in brep.Faces:
        fi = face_info(f, tol)
        if fi is not None:
            faces.append(fi)
    if len(faces) < 2:
        return None
    faces.sort(key=lambda f: -f.area)
    f1 = faces[0]
    vol = volume(brep)
    for f2 in faces[1:]:
        if dot(f1.n, f2.n) < -1 + 1e-4 and abs(f2.area - f1.area) <= 1e-3 * f1.area:
            d = abs(dot(vsub(f2.origin, f1.origin), f1.n))
            if d > tol and abs(vol - f1.area * d) <= 2e-3 * vol and d <= 0.25 * min(in_plane_dims(f1.outer, f1.n)):
                return f1, d
    return None


def classify(brep, tol):
    if not brep.IsSolid:
        return "surface"
    return "solid" if slab_info(brep, tol) else "volume"


# ---------------------------------------------------------------- 板の立体
def translated(curves, v):
    out = []
    for c in curves:
        d = c.DuplicateCurve()
        d.Transform(rg.Transform.Translation(v))
        out.append(d)
    return out


def slab_from(plane, curves, t, tol):
    """中心面の上の外形（外周と穴）から，厚さ t の立体のリストを作る．"""
    cs = translated(curves, plane.ZAxis * (-t / 2.0))
    breps = rg.Brep.CreatePlanarBreps(cs, tol)
    out = []
    for b in breps or []:
        for f in b.Faces:
            p0 = rg.Point3d(0, 0, 0)
            s = f.CreateExtrusion(rg.LineCurve(p0, padd(p0, plane.ZAxis, t)), True)
            if s is None:
                continue
            if s.SolidOrientation == rg.BrepSolidOrientation.Inward:
                s.Flip()
            out.append(s)
    return out


# ---------------------------------------------------------------- 切り込み線
def _inside(pt, outer, holes, plane, tol):
    if outer.Contains(pt, plane, tol) != rg.PointContainment.Inside:
        return False
    return all(h.Contains(pt, plane, tol) != rg.PointContainment.Inside for h in holes)


def clip_curves(curves, outer, holes, plane, tol):
    """曲線を，外周の内側かつ穴の外側の部分だけに切り詰める（外形の線の上に重なる部分も除く）．"""
    out = []
    for c in curves:
        ts = []
        for b in [outer] + list(holes):
            ev = rg.Intersect.Intersection.CurveCurve(c, b, tol, tol)
            for e in (ev or []):
                ts.append(e.ParameterA)
                if e.IsOverlap:
                    ts.extend([e.OverlapA.T0, e.OverlapA.T1])
        dom = c.Domain
        ts = sorted(set(t for t in ts if dom.T0 + 1e-9 < t < dom.T1 - 1e-9))
        pieces = list(c.Split(ts)) if ts else [c.DuplicateCurve()]
        for p in pieces:
            if p is None or p.GetLength() < 10 * tol:
                continue
            if _inside(p.PointAtNormalizedLength(0.5), outer, holes, plane, tol):
                out.append(p)
    return out


def assign_scores(boards, curves, tol, res):
    """切り込み線を，その線が載っている板に割り当てる．

    線のすべての点が板の中心面から t/2 以内にあり（表面か中心面の上），線の中点が板の外形の内側にあれば，その板の線とする．
    表（法線の側）と裏のどちらに描いたかを見て，描いた面を上にして並べる（score_up）．
    """
    lost = 0
    sides = {}
    for c in curves:
        if c is None:
            continue
        pts = [c.PointAtNormalizedLength(s / 20.0) for s in range(21)]
        best = None
        for b in boards:
            ds = [b.plane.DistanceTo(p) for p in pts]
            if max(abs(d) for d in ds) > b.t / 2.0 + 10 * tol or max(ds) - min(ds) > 10 * tol:
                continue
            # 線の一部でも板の上にあればその板の線（窓をまたぐ線は，中点が穴の中にあってもよい）
            if not any(_inside(b.plane.ClosestPoint(p), b.curves[0], b.curves[1:], b.plane, tol) for p in pts[1:-1]):
                continue
            d = sum(ds) / len(ds)
            if best is None or abs(d) < best[0]:
                best = (abs(d), b, d)
        if best is None:
            lost += 1
            continue
        _, b, d = best
        side = 1 if d > b.t / 4.0 else (-1 if d < -b.t / 4.0 else 0)
        sides.setdefault(id(b), []).append(side)
        flat = rg.Curve.ProjectToPlane(c, b.plane)
        b.scores.extend(clip_curves([flat], b.curves[0], b.curves[1:], b.plane, tol))
    for b in boards:
        s = sides.get(id(b), [])
        up, down = s.count(1), s.count(-1)
        if up and down:
            res.warn(T("板 {} の切り込み線が表と裏の両方にある．多い方（{}）を上にして並べる", "Board {} has score lines on both faces. It is laid out with the face that has more lines ({}) up").format(
                b.name, T("表", "front") if up >= down else T("裏", "back")))
        b.score_up = -1 if down > up else 1
    if lost:
        res.warn(T("どの板の上にもない切り込み線が {} 本ある（板の表面か中心面の上に描く）", "{} score line(s) are not on any board (draw them on a board face or its mid-plane)").format(lost))
    n = sum(len(b.scores) for b in boards)
    if n:
        res.info.append(T("切り込み線 {} 本（板 {} 枚）", "{} score line(s) (on {} board(s))").format(n, len([b for b in boards if b.scores])))


def offset_polygon(pts, deltas, plane):
    """多角形の辺 i（pts[i]→pts[i+1]）を外側へ deltas[i] だけ動かした多角形（角は留め）．"""
    uv = []
    for p in pts:
        ok, u, v = plane.ClosestParameter(p)
        uv.append((u, v))
    n = len(uv)
    area2 = sum(uv[i][0] * uv[(i + 1) % n][1] - uv[(i + 1) % n][0] * uv[i][1] for i in range(n))
    sgn = 1.0 if area2 > 0 else -1.0
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = uv[i], uv[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        nx, ny = sgn * dy / L, -sgn * dx / L          # 外向き
        d = deltas[i]
        lines.append((x0 + nx * d, y0 + ny * d, dx / L, dy / L))
    out = []
    for i in range(n):
        ax, ay, adx, ady = lines[i - 1]
        bx, by, bdx, bdy = lines[i]
        den = adx * bdy - ady * bdx
        if abs(den) < 1e-9:             # 平行（一直線）
            out.append((bx, by))
            continue
        s = ((bx - ax) * bdy - (by - ay) * bdx) / den
        out.append((ax + adx * s, ay + ady * s))
    return [plane.PointAt(u, v) for u, v in out]


def outward_dirs(pts, normal):
    """多角形の辺ごとの，面内の外向きの単位ベクトル．"""
    pl = rg.Plane(pts[0], normal)
    uv = [pl.ClosestParameter(p)[1:] for p in pts]
    n = len(uv)
    area2 = sum(uv[i][0] * uv[(i + 1) % n][1] - uv[(i + 1) % n][0] * uv[i][1] for i in range(n))
    out = []
    for i in range(n):
        e = unit(vsub(pts[(i + 1) % n], pts[i]))
        o = cross(e, pl.ZAxis)          # 反時計回りの多角形では外向き
        out.append(o if area2 > 0 else -o)
    return out


def _seg_on_seg(a0, a1, b0, b1, tol):
    """線分 a が線分 b と同一直線上で重なる（a の中点が b の上，または b の中点が a の上）．"""
    da, db = vsub(a1, a0), vsub(b1, b0)
    if da.Length < tol or db.Length < tol:
        return False
    if cross(unit(da), unit(db)).Length > 1e-3:
        return False
    line = rg.Line(b0, b1)
    if line.DistanceTo(a0, False) > tol or line.DistanceTo(a1, False) > tol:
        return False

    def on(p, q0, q1):
        ln = rg.Line(q0, q1)
        s = ln.ClosestParameter(p)
        L = ln.Length
        return -tol / L < s < 1 + tol / L

    ma = rg.Point3d((a0.X + a1.X) / 2, (a0.Y + a1.Y) / 2, (a0.Z + a1.Z) / 2)
    mb = rg.Point3d((b0.X + b1.X) / 2, (b0.Y + b1.Y) / 2, (b0.Z + b1.Z) / 2)
    return on(ma, b0, b1) or on(mb, a0, a1)


def extend_corners(boards, tol, res):
    """面・ボリュームの板で，ほかの板と辺を共有するとき，角がふさがるだけ外形を広げる．

    板 A の辺が板 B の外周の辺と重なるとき，A をその辺から外へ
      δ = max(0, (o_B ± t_B/2) · (u_A·n_B))
    だけ広げる（u_A：A の辺の面内の外向き，n_B と o_B：B の基準の面の法線と中心面のずれ）．
    出隅のボリュームでは 0，入隅のボリュームでは t，中心に板厚を付けた面では t/2 になる．
    """
    cand = [b for b in boards if b.kind in ("surface", "volume") and b.ref_poly is not None]
    skipped = [b for b in boards if b.kind in ("surface", "volume") and b.ref_poly is None]
    new = {}                    # 元の多角形で全部の δ を求めてから広げる
    for a in cand:
        pts = a.ref_poly
        outs = outward_dirs(pts, a.ref_n)
        deltas = [0.0] * len(pts)
        for b in boards:
            if b is a or b.kind not in ("surface", "volume") or abs(dot(a.ref_n, b.ref_n)) > 1 - PAR:
                continue
            bpts = b.ref_poly
            if bpts is None:
                continue
            for i in range(len(pts)):
                a0, a1 = pts[i], pts[(i + 1) % len(pts)]
                for k in range(len(bpts)):
                    if _seg_on_seg(a0, a1, bpts[k], bpts[(k + 1) % len(bpts)], tol * 10):
                        kk = dot(outs[i], b.ref_n)
                        d = max(0.0, (b.ref_off + b.t / 2) * kk, (b.ref_off - b.t / 2) * kk)
                        deltas[i] = max(deltas[i], d)
                        break
        if any(d > tol for d in deltas):
            new[id(a)] = offset_polygon(pts, deltas, rg.Plane(pts[0], a.ref_n))
    for a in cand:
        if id(a) in new:
            a.ref_poly = new[id(a)]
            a.ref_outer = rg.PolylineCurve(a.ref_poly + [a.ref_poly[0]])
    if skipped:
        res.remark(T("外周に曲線を含む板（{}）は，角をふさぐ処理を省いた", "Corner closing was skipped for boards with curved outlines ({})").format(", ".join(b.name for b in skipped)))


def make_boards(geos, t=2.0, scale=1.0, mode="auto", side="center", tol=0.001, scores=None):
    """入力の形状から板を作る．

    geos：Rhino の形状のリスト．t：板厚 [mm]（面とボリューム）．数かリスト．リストなら geos[i] に t[i] を使い，
          足りない分は最後の値を使う．ソリッドはそれ自身の厚さを使う．
    scale：縮尺の分母（100 で 1/100 に縮める）．mode：auto / surface / solid / volume．
    side：面に板厚を付ける位置．center（面が板厚の中心），front（面の法線の側），back（反対側）．
    scores：切り込み線にする曲線（3D の板の表面か中心面の上に描いたもの．縮尺 scale は同じく効く）．
    """
    res = Result()
    ts_in = [float(x) for x in t] if isinstance(t, (list, tuple)) else [float(t if t is not None else 2.0)]
    if not ts_in:
        ts_in = [2.0]
    if any(x <= 0 for x in ts_in):
        raise ValueError(T("板厚 t は正の値にする", "Board thickness t must be positive"))
    if len(ts_in) > 1 and len(ts_in) != len(geos):
        res.remark(T("板厚 t の数（{}）が入力 G の数（{}）と違う．足りない分は最後の値 {:g} mm を使った", "The number of thicknesses t ({}) differs from the number of inputs G ({}). The last value {:g} mm was used for the rest").format(
            len(ts_in), len(geos), ts_in[-1]))
    if scale is None or scale <= 0:
        raise ValueError(T("縮尺 scale は正の値にする（1/100 なら 100）", "Scale must be positive (100 for 1/100)"))
    if mode not in ("auto", "surface", "solid", "volume"):
        raise ValueError(T("mode は auto，surface，solid，volume のいずれか（与えたのは {}）", "mode must be auto, surface, solid or volume (got {})").format(mode))
    sides = {"center": 0.0, "front": 1.0, "back": -1.0}
    if side not in sides:
        raise ValueError(T("side は center，front，back のいずれか（与えたのは {}）", "side must be center, front or back (got {})").format(side))
    xf = rg.Transform.Scale(rg.Point3d.Origin, 1.0 / scale)
    boards = []
    count = {"surface": 0, "solid": 0, "volume": 0}

    def add_face(fi, kind, src, off, tt):
        b = Board(str(len(boards) + 1), None, tt, kind, src)
        b.ref_n, b.ref_off = fi.n, off
        b.ref_outer, b.ref_holes = fi.outer, list(fi.holes)
        b.ref_poly = polygon(fi.outer, tol)
        boards.append(b)
        return b

    for i, g in enumerate(geos):
        label = T("入力 {}", "input {}").format(i)
        t = ts_in[min(i, len(ts_in) - 1)]
        try:
            br = to_brep(g)
        except ValueError as e:
            res.warn(T("{}：{}", "{}: {}").format(label, e))
            continue
        if br is None:
            continue
        if scale != 1:
            br.Transform(xf)
        kind = classify(br, tol) if mode == "auto" else mode
        if kind in ("solid", "volume") and not br.IsSolid:
            res.warn(T("{} は閉じていないので，面として扱った", "{} is not closed, so it was treated as surfaces").format(label))
            kind = "surface"
        if kind == "solid":
            si = slab_info(br, tol)
            if si is None:
                res.warn(T("{} は板の形（厚さが一定の柱状）でないので，ボリュームとして扱った", "{} is not a board shape (a prism of constant thickness), so it was treated as a volume").format(label))
                kind = "volume"
            else:
                f1, d = si
                b = Board(str(len(boards) + 1), None, d, "solid", i)
                b.ref_n, b.ref_off = f1.n, -d / 2.0
                b.ref_outer, b.ref_holes = f1.outer, list(f1.holes)
                b.slab = br
                boards.append(b)
                count["solid"] += 1
                continue
        if kind == "volume":
            br.MergeCoplanarFaces(tol)
            sgn = -1.0 if br.SolidOrientation == rg.BrepSolidOrientation.Inward else 1.0
            nonplanar = 0
            for f in br.Faces:
                fi = face_info(f, tol)
                if fi is None:
                    nonplanar += 1
                    continue
                if sgn < 0:
                    fi.n.Reverse()
                add_face(fi, "volume", i, -t / 2.0, t)
                count["volume"] += 1
            if nonplanar:
                res.warn(T("{} の曲面 {} 面は板にできないので除いた（スチレンボードは平らな板のみ）", "{}: {} curved face(s) cannot become boards and were removed (styrene board is flat only)").format(label, nonplanar))
            continue
        # 面
        nonplanar = 0
        for f in br.Faces:
            fi = face_info(f, tol)
            if fi is None:
                nonplanar += 1
                continue
            add_face(fi, "surface", i, sides[side] * t / 2.0, t)
            count["surface"] += 1
        if nonplanar:
            res.warn(T("{} の曲面 {} 面は板にできないので除いた（スチレンボードは平らな板のみ）", "{}: {} curved face(s) cannot become boards and were removed (styrene board is flat only)").format(label, nonplanar))

    extend_corners(boards, tol, res)

    out = []
    for b in boards:
        n = b.ref_n
        v = n * b.ref_off
        outer = b.ref_outer if b.ref_poly is None or b.kind == "solid" else rg.PolylineCurve(b.ref_poly + [b.ref_poly[0]])
        curves = translated([outer] + b.ref_holes, v)
        c = curve_area(curves[0])[1]
        b.plane = board_plane(c, n)
        b.curves = [rg.Curve.ProjectToPlane(x, b.plane) for x in curves]
        if b.slab is None:
            s = slab_from(b.plane, b.curves, b.t, tol)
            if not s:
                res.warn(T("板 {} の立体を作れなかった（外形が閉じていない可能性）", "Could not make the solid of board {} (the outline may not be closed)").format(b.name))
                continue
            b.slab = s[0]
        out.append(b)
    res.boards = out
    if scores:
        sc = []
        for c in scores:
            if isinstance(c, rg.Curve):
                d = c.DuplicateCurve()
                if scale != 1:
                    d.Transform(xf)
                sc.append(d)
            else:
                res.warn(T("切り込み線 score には曲線をつなぐ（{} は除いた）", "Connect curves to score ({} was removed)").format(type(c).__name__))
        assign_scores(out, sc, tol, res)
    ts = sorted(set(round(b.t, 3) for b in out))
    res.info.append(T("板 {} 枚（面 {}，ソリッド {}，ボリューム {}）", "{} board(s) (surfaces {}, solids {}, volumes {})").format(len(out), count["surface"], count["solid"],
                                                              count["volume"]))
    res.info.append(T("板厚 ", "Thickness ") + T("，", ", ").join("{:g} mm".format(x) for x in ts))
    if not out:
        res.warn(T("板が 1 枚もできなかった", "No boards were made"))
    return res


# ---------------------------------------------------------------- 納まり
def priority_scores(boards, rule="floor", prio=None):
    """優先度（大きいほど勝つ＝欠き取られない）．prio を与えれば最優先で使う．"""
    rules = ("floor", "wall", "order", "area")
    if rule not in rules:
        raise ValueError(T("rule は floor，wall，order，area のいずれか（与えたのは {}）", "rule must be floor, wall, order or area (got {})").format(rule))
    out = []
    for i, b in enumerate(boards):
        horiz = 1 if abs(b.plane.ZAxis.Z) > 1 - PAR else 0
        p = float(prio[i]) if prio is not None and i < len(prio) and prio[i] is not None else 0.0
        a = round(b.area, 6)
        if rule == "floor":
            key = (p, horiz, a, -i)
        elif rule == "wall":
            key = (p, 1 - horiz, a, -i)
        elif rule == "area":
            key = (p, a, -i)
        else:
            key = (p, -i)
        out.append(key)
    return out


def bool_diff(breps, cutters, tol):
    """breps から cutters を順に引く．失敗した cutter の番号も返す．"""
    cur = list(breps)
    fails = []
    for ci, c in enumerate(cutters):
        cbb = c.GetBoundingBox(True)
        nxt = []
        for b in cur:
            if not bb_overlap(b.GetBoundingBox(True), cbb, tol):
                nxt.append(b)
                continue
            r = rg.Brep.CreateBooleanDifference(b, c, tol)
            if r is None:
                fails.append(ci)
                nxt.append(b)
            else:
                nxt.extend(list(r))
        cur = nxt
    return cur, fails


def bool_inter(a, b, tol):
    if not bb_overlap(a.GetBoundingBox(True), b.GetBoundingBox(True), tol):
        return []
    r = rg.Brep.CreateBooleanIntersection(a, b, tol)
    return list(r) if r else []


def _range(breps, origin, axis):
    vals = [dot(vsub(v.Location, origin), axis) for b in breps for v in b.Vertices]
    return min(vals), max(vals)


def half_cutter(a, b, inter, upper, clr, big):
    """相欠き：板 a から，板 b と交わる部分の半分（upper なら上半分）を欠き取る立体．"""
    L = unit(cross(a.plane.ZAxis, b.plane.ZAxis))
    if L.Z < -1e-9 or (abs(L.Z) <= 1e-9 and (L.X < -1e-9 or (abs(L.X) <= 1e-9 and L.Y < 0))):
        L.Reverse()
    ok, line = rg.Intersect.Intersection.PlanePlane(a.plane, b.plane)
    p0 = line.From
    s0, s1 = _range(inter, p0, L)
    origin = padd(p0, L, (s0 + s1) / 2.0)
    pl = rg.Plane(origin, L, unit(b.plane.ZAxis))
    xr = rg.Interval(0, big) if upper else rg.Interval(-big, 0)
    h = b.t / 2.0 + clr / 2.0
    return rg.Box(pl, xr, rg.Interval(-h, h), rg.Interval(-big, big)).ToBrep()


def tab_solids(l, w, inter, tw, tn, clr, tol):
    """ほぞ：負ける板 l に残す突起（重なりの一部）と，勝つ板 w に開ける穴（貫通）．"""
    nl, nw = unit(l.plane.ZAxis), unit(w.plane.ZAxis)
    e = unit(cross(nl, nw))
    tabs, slots = [], []
    for piece in inter:
        bb = piece.GetBoundingBox(True)
        O = bb.Center
        pl = rg.Plane(O, e, nl)
        z = pl.ZAxis
        e0, e1 = _range([piece], O, e)
        y0, y1 = _range([piece], O, nl)
        z0, z1 = _range([piece], O, z)
        Lc = e1 - e0
        if tn and tn > 0:
            N = int(tn)
            while N > 0 and N * tw > 0.8 * Lc:
                N -= 1
        else:
            N = int(Lc // (4.0 * tw)) if Lc >= 4.0 * tw else (1 if Lc >= 2.0 * tw else 0)
        zw = dot(vsub(w.plane.Origin, O), z)
        for k in range(N):
            c = e0 + (k + 0.5) * Lc / N
            box = rg.Box(pl, rg.Interval(c - tw / 2.0, c + tw / 2.0), rg.Interval(y0 - 1, y1 + 1),
                         rg.Interval(z0 - 1, z1 + 1)).ToBrep()
            tabs.extend(bool_inter(box, piece, tol))
            hw = (tw + clr) / 2.0
            slots.append(rg.Box(pl, rg.Interval(c - hw, c + hw), rg.Interval(y0 - clr / 2.0, y1 + clr / 2.0),
                                rg.Interval(zw - w.t / 2.0 - 1, zw + w.t / 2.0 + 1)).ToBrep())
    return tabs, slots


def section_loops(brep, plane, off, tol):
    pl = rg.Plane(plane)
    pl.Origin = padd(plane.Origin, plane.ZAxis, off)
    ok, crvs, pts = rg.Intersect.Intersection.BrepPlane(brep, pl, tol)
    if not ok or not crvs:
        return []
    out = []
    for c in rg.Curve.JoinCurves(crvs, 2 * tol):
        if not c.IsClosed:
            c.MakeClosed(10 * tol)
        if c.IsClosed:
            out.append(rg.Curve.ProjectToPlane(c, plane))
    return out


def _same_loops(a, b, tol):
    if len(a) != len(b):
        return False
    ka = sorted(curve_area(c)[0] for c in a)
    kb = sorted(curve_area(c)[0] for c in b)
    return all(abs(x - y) <= max(1e-6 * max(x, y), tol * tol) for x, y in zip(ka, kb))


def group_regions(curves, plane, tol):
    """閉曲線を，外周とその穴の組に分ける．"""
    items = sorted(curves, key=lambda c: -curve_area(c)[0])
    n = len(items)
    inside = [[False] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                r = rg.Curve.PlanarClosedCurveRelationship(items[i], items[j], plane, tol)
                inside[i][j] = r == rg.RegionContainment.AInsideB
    depth = [sum(inside[i]) for i in range(n)]
    regions = []
    idx = {}
    for i in range(n):
        if depth[i] % 2 == 0:
            idx[i] = len(regions)
            regions.append((items[i], []))
    for i in range(n):
        if depth[i] % 2 == 1:
            parents = [j for j in range(n) if inside[i][j] and depth[j] == depth[i] - 1]
            if parents:
                regions[idx[parents[0]]][1].append(items[i])
    return regions


def outline_regions(brep, plane, t, tol):
    """板の立体の外形（外周と穴の組のリスト）．板厚の全体がそろう部分だけを取る．

    中心面と表裏の近くの 3 か所で切り，同じなら中心面の切り口を使う．違えば（厚さの一部だけ残る薄片がある），
    表裏の切り口の立体の共通部分を中心面で切る（レーザーは板を貫通して切るため）．
    """
    eps = max(0.02 * t, 10 * tol)
    mid = section_loops(brep, plane, 0.0, tol)
    top = section_loops(brep, plane, t / 2.0 - eps, tol)
    bot = section_loops(brep, plane, -(t / 2.0 - eps), tol)
    loops = mid
    if not (_same_loops(mid, top, tol) and _same_loops(mid, bot, tol)) and top and bot:
        # 斜めに欠かれると，切り口は板厚の途中（立体の頂点の高さ）でいちばん深くなることがある（V 字形）．
        # 表・裏・中心と，板厚の中にある頂点の高さのすべてで切り，その共通部分を板厚の全体がそろう部分とする
        # 頂点の高さちょうどでは欠き取りの面と重なることがあるので，そのわずか上と下で切る
        levels = [0.0, t / 2.0 - eps, -(t / 2.0 - eps)]
        dz = max(20 * tol, 0.002 * t)
        for v in brep.Vertices:
            off = dot(vsub(v.Location, plane.Origin), plane.ZAxis)
            for z in (off - dz, off + dz):
                if -(t / 2.0 - eps) < z < t / 2.0 - eps and all(abs(z - w) > dz / 2 for w in levels):
                    levels.append(z)
        secs = [mid, top, bot] + [section_loops(brep, plane, z, tol) for z in levels[3:]]
        if not all(secs):
            # どこかの高さで切り口がない切れ端（斜めに欠かれた先など）は，板厚の全体がそろう部分がないので捨てる
            return []
        uniq = []                       # 同じ切り口は 1 つにする（同じ立体どうしの Boolean は失敗しやすい）
        for sec in secs:
            if not any(_same_loops(sec, u, tol) for u in uniq):
                uniq.append(sec)
        # 立体の上下の面がそろうと Boolean が失敗しやすいので，高さを少しずつ変える
        core = slab_from(plane, uniq[0], 2 * t, tol)
        for k, sec in enumerate(uniq[1:]):
            prisms = slab_from(plane, sec, 2 * t * (1.0 + 0.07 * (k + 1)), tol)
            core = [z for x in core for y in prisms for z in bool_inter(x, y, tol)]
            if not core:
                break
        loops = []
        for c in core:
            loops.extend(section_loops(c, plane, 0.0, tol))
        if not loops:
            # 切り口どうしが重ならなければ捨てる．重なるのに共通部分が取れなかったとき（Boolean の失敗）だけ中心面を使う
            disjoint = all(rg.Curve.PlanarClosedCurveRelationship(a, b, plane, tol) == rg.RegionContainment.Disjoint
                           for a in top for b in bot)
            loops = [] if disjoint else mid
    return group_regions(loops, plane, tol)


def make_joints(boards, rule="floor", prio=None, cross_mode="split", tabs=False, tw=None, tn=0, clr=0.1, tol=0.001):
    """板どうしの重なりを解く．

    rule：優先順位の規則．floor（水平の板が勝つ），wall（鉛直の板が勝つ），order（入力の順），area（大きい板）．
          同じ優先度なら面積の大きい板，さらに入力の順で決める．
    prio：板ごとの優先度（大きいほど勝つ）．rule より先に効く．
    cross_mode：板どうしが十字に交差するとき．split（負ける板を分割），halve（相欠き）．
    tabs：突き付けの接合にほぞを付ける．tw：ほぞの幅（None なら接する 2 枚の厚い方の板厚 × TAB_RATIO，
          最小 TAB_MIN），tn：1 か所のほぞの数（0 で自動），clr：すき間．
    """
    res = Result()
    if cross_mode not in ("split", "halve"):
        raise ValueError(T("cross は split か halve（与えたのは {}）", "cross must be split or halve (got {})").format(cross_mode))
    if tabs and tw is not None and tw <= 0:
        raise ValueError(T("ほぞの幅 tw は正の値にする（省けば板厚から決める）", "Tab width tw must be positive (leave it empty to use the board thickness)"))
    n = len(boards)
    if prio and len(prio) != n:
        res.warn(T("prio の数（{}）が板の数（{}）と合わない．足りない分は 0 とした", "The number of prio values ({}) does not match the number of boards ({}). Missing values were set to 0").format(len(prio), n))
    score = priority_scores(boards, rule, prio)
    slabs = [b.slab for b in boards]
    vols = [volume(s) for s in slabs]
    bbs = [s.GetBoundingBox(True) for s in slabs]
    big = 10.0 * max(bb.Diagonal.Length for bb in bbs) if bbs else 1.0
    cut = [[] for _ in range(n)]
    add = [[] for _ in range(n)]            # (立体, 勝つ板の番号)
    cnt = {"butt": 0, "split": 0, "halve": 0, "tab": 0}
    for i in range(n):
        for j in range(i + 1, n):
            if not bb_overlap(bbs[i], bbs[j], tol):
                continue
            inter = bool_inter(slabs[i], slabs[j], tol)
            vI = sum(volume(x) for x in inter)
            if vI <= 1e-6 * min(vols[i], vols[j]):
                continue
            w, l = (i, j) if score[i] > score[j] else (j, i)
            bw, bl = boards[w], boards[l]
            c = abs(dot(bw.plane.ZAxis, bl.plane.ZAxis))
            if c > 1 - PAR:
                res.warn(T("板 {} と {} が同じ向きで重なっている．{} から重なりを除いた", "Boards {} and {} overlap in the same direction. The overlap was removed from {}").format(bw.name, bl.name, bl.name))
                cut[l].append(slabs[w])
                continue
            # 負ける板が 2 つに分かれるなら十字の交差（分割の数を数えるので，split のときも調べる）
            w_split = False
            dl = rg.Brep.CreateBooleanDifference(slabs[l], slabs[w], tol)
            l_split = dl is not None and len(dl) >= 2
            if cross_mode == "halve" and l_split:
                dw = rg.Brep.CreateBooleanDifference(slabs[w], slabs[l], tol)
                w_split = dw is not None and len(dw) >= 2
            if cross_mode == "halve" and l_split and w_split:
                cut[l].append(half_cutter(bl, bw, inter, True, clr, big))
                cut[w].append(half_cutter(bw, bl, inter, False, clr, big))
                cnt["halve"] += 1
                continue
            cut[l].append(slabs[w])
            if l_split:
                cnt["split"] += 1
            else:
                cnt["butt"] += 1
            if tabs and not l_split:
                if c < PAR:
                    w_ = tw if tw is not None else max(TAB_MIN, TAB_RATIO * max(bl.t, bw.t))
                    tb, sl = tab_solids(bl, bw, inter, w_, tn, clr, tol)
                    add[l].extend((x, w) for x in tb)
                    cut[w].extend(sl)
                    cnt["tab"] += len(tb)
                else:
                    res.remark(T("板 {} と {} は直交していないので，ほぞを付けなかった", "Boards {} and {} are not perpendicular, so no tabs were added").format(bw.name, bl.name))

    out = []
    for i, b in enumerate(boards):
        pieces, fails = bool_diff([slabs[i]], cut[i], tol)
        if fails:
            res.warn(T("板 {} の欠き取りが {} か所で失敗した（形状を確かめる）", "Cutting board {} failed at {} place(s) (check the geometry)").format(b.name, len(fails)))
        if add[i] and pieces:
            tabs_i = []
            for tab, w in add[i]:
                # 勝つ板 w よりさらに優先される板の部分は除く（3 枚が集まる角）
                higher = [slabs[k] for k in range(n) if score[k] > score[w] and k != i]
                tp, _ = bool_diff([tab], higher, tol)
                tabs_i.extend(tp)
            if tabs_i:
                u = rg.Brep.CreateBooleanUnion(pieces + tabs_i, tol)
                if u:
                    pieces = list(u)
                else:
                    res.warn(T("板 {} にほぞを付けられなかった", "Could not add tabs to board {}").format(b.name))
        regions = []
        for p in pieces:
            if volume(p) <= 1e-9 * max(vols[i], 1e-12):
                continue
            regions.extend(outline_regions(p, b.plane, b.t, tol))
        regions = [r for r in regions if curve_area(r[0])[0] > tol * tol * 1e3]
        if not regions:
            res.warn(T("板 {} はほかの板にすべて欠き取られた", "Board {} was entirely cut away by other boards").format(b.name))
            continue
        regions.sort(key=lambda r: -curve_area(r[0])[0])
        for k, (outer, holes) in enumerate(regions):
            name = b.name if len(regions) == 1 else b.name + "abcdefghijklmnopqrstuvwxyz"[k % 26]
            nb = Board(name, rg.Plane(b.plane), b.t, b.kind, b.src)
            nb.curves = [outer] + holes
            nb.score_up = b.score_up
            if b.scores:        # 欠き取りや分割の後に残った部分だけに切り詰める
                nb.scores = clip_curves(b.scores, outer, holes, nb.plane, tol)
            s = slab_from(nb.plane, nb.curves, nb.t, tol)
            nb.slab = s[0] if s else None
            out.append(nb)

    # 重なりが残っていないか．直角でない角では，板厚の面の近くで切り口を取る都合で細い残りが出る．
    # 平均の断面積（体積 ÷ 長さ）が OVER_MIN より小さいものはレーザーの切り幅より細いので，注記にとどめる
    over, tiny = [], []
    for i in range(len(out)):
        for j in range(i + 1, len(out)):
            a, b = out[i].slab, out[j].slab
            if a is None or b is None:
                continue
            pieces = bool_inter(a, b, tol)
            v = sum(volume(x) for x in pieces)
            if v > 1e-6 * min(volume(a), volume(b)):
                bb = rg.BoundingBox.Empty
                for x in pieces:
                    bb.Union(x.GetBoundingBox(True))
                L = max(bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y, bb.Max.Z - bb.Min.Z, tol)
                text = T("{} と {}（{:.3g} mm³）", "{} and {} ({:.3g} mm3)").format(out[i].name, out[j].name, v)
                (tiny if v / L < OVER_MIN else over).append(text)
    if over:
        res.warn(T("重なりが残った：", "Overlaps remain: ") + T("，", ", ").join(over))
    if tiny:
        res.remark(T("直角でない角に，レーザーの切り幅より細い重なりが {} か所残った（切るのには差し支えない）：{}", "{} overlap(s) thinner than the laser kerf remain at non-right-angle corners (no problem for cutting): {}").format(
            len(tiny), T("，", ", ").join(tiny)))
    res.boards = out
    res.info.append(T("板 {} 枚", "{} board(s)").format(len(out)))
    res.info.append(T("突き付け {} か所，分割 {} か所，相欠き {} か所，ほぞ {} 個", "butt joints {}, splits {}, half-laps {}, tabs {}").format(
        cnt["butt"], cnt["split"], cnt["halve"], cnt["tab"]))
    res.counts = cnt
    res.overlaps = over
    return res
