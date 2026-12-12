"""事例：山とビル群のある敷地模型（Rhino の中で tools\\rhino_build.py の site から呼ぶ）．

実寸（mm）で描いた 400 m × 300 m の敷地周辺を，1/1000，板厚 2 mm の模型にする．
  ・山：等高線模型（高さ 50 m，25 層）．間隔 2 m（= 板厚 2 mm × 1000）の層を積む．面は層の上面に描き，板は面の下に付ける（side = back）
  ・ビル群：閉じたボリューム（中空の箱）
  ・道路：地面の板の切り込み線
  ・作品を置く敷地：地面の板から抜き取れる別の板（何も置かずにエスキスでき，スタディ模型ごと差し替えられる）
出力：examples\\02_site.gh，examples\\img\\site.png
"""
import math

import Rhino.Geometry as rg

TOL = 0.001
M = 1000.0                      # 1 m（モデルの単位は mm）
WX, WY = 400 * M, 300 * M       # 模型の範囲
SITE = (210 * M, 80 * M, 270 * M, 140 * M)     # 作品を置く敷地（x0, y0, x1, y1）
STEP = 2 * M                    # 等高線の間隔（板厚 2 mm × 1/1000）
LEVELS = 25                     # 層の数（山の高さ 50 m）
PEAK = (70 * M, 250 * M)        # 山の裾の中心（北西．裾は範囲の外にはみ出す）
R0 = (150 * M, 120 * M)         # いちばん下の等高線の半径
BUILDINGS = [                   # (x0, y0, 幅, 奥行, 高さ) [m]
    (300, 20, 30, 25, 45), (340, 20, 40, 30, 30), (300, 60, 25, 25, 60), (340, 70, 35, 25, 24),
    (300, 110, 30, 30, 36), (350, 115, 30, 30, 51), (220, 20, 40, 30, 18), (150, 20, 40, 25, 27),
    (300, 180, 30, 30, 33), (345, 185, 40, 35, 42), (300, 240, 35, 35, 21), (350, 250, 35, 30, 27),
    (230, 190, 30, 25, 15),
]
ROADS = [                       # 道路の両側の線 [m]
    ((200, 155), (400, 155)), ((200, 167), (400, 167)),         # 東西の道路（幅 12 m）
    ((278, 0), (278, 155)), ((290, 0), (290, 155)),             # 南北の道路
]
ANSWERS = {"model": "auto", "side": "outer", "scale": "custom", "scale_value": "1000", "t": "2", "rule": "floor",
           "cross": "split", "tabs": "no", "sheet": "A2", "score": "yes"}


def _rect(x0, y0, x1, y1, z=0.0):
    return rg.PolylineCurve([rg.Point3d(x0, y0, z), rg.Point3d(x1, y0, z), rg.Point3d(x1, y1, z),
                             rg.Point3d(x0, y1, z), rg.Point3d(x0, y0, z)])


def _plate(curves):
    """閉曲線（外周と穴）から，法線が上を向く平らな面．"""
    b = rg.Brep.CreatePlanarBreps(curves, TOL)[0]
    f = b.Faces[0]
    n = f.NormalAt(f.Domain(0).Mid, f.Domain(1).Mid)
    if n.Z < 0:
        b.Flip()
    return b


def contour(k):
    """k 番目（1 から）の等高線の閉曲線（範囲の外は切り取る）．中心は高くなるほど北西へずれる．"""
    z = k * STEP
    s = (1.0 - (k - 1) / float(LEVELS)) ** 0.85
    cx, cy = PEAK[0] - 1.5 * M * k, PEAK[1] + 1.0 * M * k
    pts = []
    for i in range(72):
        th = 2 * math.pi * i / 72
        f = 1.0 + 0.08 * math.sin(3 * th + 0.35 * k) + 0.05 * math.sin(5 * th + 1.0) + 0.03 * math.cos(7 * th - 0.2 * k)
        pts.append(rg.Point3d(cx + R0[0] * s * f * math.cos(th), cy + R0[1] * s * f * math.sin(th), z))
    pts.append(pts[0])
    c = rg.PolylineCurve(pts)
    cut = rg.Curve.CreateBooleanIntersection(c, _rect(0, 0, WX, WY, z), TOL)
    return list(cut) if cut else []


def box(x, y, w, d, h):
    return rg.Brep.CreateFromBox(rg.BoundingBox(rg.Point3d(x * M, y * M, 0), rg.Point3d((x + w) * M, (y + d) * M, h * M)))


def model():
    """(名前, 形) のリスト．"""
    items = [("地面", _plate([_rect(0, 0, WX, WY), _rect(*SITE)])),        # 敷地の穴をあけた地面
             ("敷地（抜き取れる）", _plate([_rect(*SITE)]))]
    for k in range(1, LEVELS + 1):
        for j, c in enumerate(contour(k)):
            items.append(("等高線 {} m{}".format(int(k * STEP / M), "" if j == 0 else " ({})".format(j + 1)), _plate([c])))
    for i, b in enumerate(BUILDINGS):
        items.append(("ビル {}".format(i + 1), box(*b)))
    return items


def roads():
    return [rg.LineCurve(rg.Point3d(a[0] * M, a[1] * M, 0), rg.Point3d(b[0] * M, b[1] * M, 0)) for a, b in ROADS]


def check_layout(log):
    """配置の前提：ビルと敷地が山の等高線の外にあり，互いに重ならないこと．"""
    base = contour(1)
    probs = []
    rects = [("敷地", SITE)] + [("ビル {}".format(i + 1), (x * M, y * M, (x + w) * M, (y + d) * M))
                                for i, (x, y, w, d, h) in enumerate(BUILDINGS)]
    for name, (x0, y0, x1, y1) in rects:
        r = _rect(x0, y0, x1, y1, STEP)
        for c in base:
            rel = rg.Curve.PlanarCurveCollision(r, c, rg.Plane.WorldXY, TOL) or \
                rg.Curve.PlanarClosedCurveRelationship(r, c, rg.Plane.WorldXY, TOL) != rg.RegionContainment.Disjoint
            if rel:
                probs.append(name + " と山")
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            a, b = rects[i][1], rects[j][1]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                probs.append(rects[i][0] + " と " + rects[j][0])
    log("site layout problems:", probs)
    return not probs


def run(root, log):
    import samples as SM
    import example_common as C
    ok_pos = check_layout(log)
    pf, cv, st, built, G, W = C.start(log, ANSWERS)
    items = model()
    C.fill(built, [b for _, b in items], roads())
    x0, y0 = 360.0, 560.0
    desc = ["事例：山とビル群のある敷地模型（1/1000，板厚 2 mm）",
            "実寸（mm）で描いた 400 m × 300 m の敷地周辺．作品を置く敷地（60 m × 60 m）は何も置かず，地面の板から抜き取れる別の板にした．",
            "エスキスでは敷地の板の上でスタディ模型をつくり，敷地の板ごと差し替えられる．",
            "山は等高線模型：面は各層の上面に描き，板は面の下に付ける（side = back．アンケートでは「外側の面」にあたる）．",
            "等高線の間隔 2 m は，板厚 2 mm × 1/1000 に合わせてある．板厚を変えるときは等高線の間隔も変える（層が重なるか，すき間があく）．",
            "ビル群は閉じたボリューム（mode = auto で自動で見分ける）で，外皮の内側に板を付けた中空の箱になる．",
            "道路は地面の面の上に描いた線で，切り込み線として彫る．敷地の穴の中の線は除かれる．"]
    SM.panel(cv, "\n".join(desc), x0, y0 - 470, 1680, 250, color=(235, 245, 255))
    r = C.row(built, "板厚 2 mm．等高線，ビル群，抜き取れる敷地")
    m, msgs = C.finish(root, cv, r, "事例：山とビル群のある敷地模型（1/1000）", "site.png", "02_site.gh", log, tags=False)
    kinds = {}
    for b in G.flatten([g for g in cv.out(built["board"], "B")]):
        kinds[b.kind] = kinds.get(b.kind, 0) + 1
    nvol = len(BUILDINGS) * 6
    ncont = len([n for n, _ in items if n.startswith("等高線")])
    checks = {"layout of the model": ok_pos, "boards": m["nboards"] == len(items) - len(BUILDINGS) + nvol,
              "all contour levels": ncont >= LEVELS,
              "no warning": not C.bad_messages(msgs), "roads engraved": m["nsc"] >= len(ROADS),
              "kinds": kinds.get("volume") == nvol and kinds.get("surface") == len(items) - len(BUILDINGS)}
    log("site checks:", checks, "boards", m["nboards"], "kinds", kinds, "sheets", m["nsheets"], "score", m["nsc"])
    return all(checks.values())
