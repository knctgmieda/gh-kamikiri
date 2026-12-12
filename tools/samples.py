"""パラメータごとの違いを見比べるサンプルを作る（Rhino の中で tools\\rhino_build.py の samples から呼ぶ）．

1 つのファイルで 1 つのパラメータを扱い，値だけを変えた例を横に並べる（GH の画面では行，Rhino の上では左から右）．
インストールしたプラグインのコンポーネントで組むので，配った .gh はプラグインを入れた PC でそのまま開ける．

出力：examples\\NN_*.gh と examples\\img\\NN_*.png（上が 3D，下がシートの配置）．
"""
import os
import re
import shutil
import sys

import Rhino
import Rhino.Geometry as rg
import System
import System.Drawing as sd

TOL = 0.001
T_ITEMS = [1.0, 2.0, 3.0, 5.0, 7.0]
LISTS = {"mode": ["auto", "surface", "solid", "volume"], "side": ["center", "front", "back"],
         "rule": ["floor", "wall", "order", "area"], "cross": ["split", "halve"]}
ROWH = 270          # GH の画面の行の高さ
COL = {"desc": 20, "geo": 360, "board": 700, "joint": 1090, "layout": 1480, "info": 1780}
BOARD_COLOR = (238, 236, 228)       # 画像の板の色（スチレンボード）
HORIZ_COLOR = (196, 218, 240)       # 画像の水平の板（床・屋根）の色
STUDY_COLOR = (40, 255, 190, 60)    # サンプル全体のグループの色（ARGB）
ROW_COLOR = (45, 60, 120, 220)      # GH の画面の行のグループの色（ARGB）


# ------------------------------------------------------------------ 形状（模型の寸法 mm）
def _v(p):
    return rg.Vector3d(*p)


def plate(outer, holes=(), out=None):
    """平らな面．out を与えれば，法線がその向きになるよう面の向きをそろえる．"""
    crvs = [rg.PolylineCurve([rg.Point3d(*p) for p in list(pts) + [pts[0]]]) for pts in [outer] + list(holes)]
    b = rg.Brep.CreatePlanarBreps(crvs, TOL)[0]
    if out is not None:
        f = b.Faces[0]
        ok, pl = f.TryGetPlane(TOL)
        n = rg.Vector3d(pl.ZAxis)
        if f.OrientationIsReversed:
            n.Reverse()
        if rg.Vector3d.Multiply(n, _v(out)) < 0:
            b.Flip()
    return b


def box_faces(o, W=80.0, D=50.0, H=40.0, top=True, south_holes=()):
    """箱を面で描いたもの（法線は外向き）．順序：床，（屋根），南，東，北，西．"""
    x0, y0, z0 = o
    x1, y1, z1 = x0 + W, y0 + D, z0 + H
    floor = plate([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], out=(0, 0, -1))
    roof = plate([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], out=(0, 0, 1))
    south = plate([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], south_holes, out=(0, -1, 0))
    east = plate([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], out=(1, 0, 0))
    north = plate([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], out=(0, 1, 0))
    west = plate([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], out=(-1, 0, 0))
    return [floor] + ([roof] if top else []) + [south, east, north, west]


def _box(a, b):
    return rg.Box(rg.BoundingBox(rg.Point3d(*a), rg.Point3d(*b))).ToBrep()


def box_volume(o, W=80.0, D=50.0, H=40.0):
    x0, y0, z0 = o
    return [_box((x0, y0, z0), (x0 + W, y0 + D, z0 + H))]


def box_solids(o, W=80.0, D=50.0, H=40.0, s=3.0):
    """箱を板厚 s の直方体で描いたもの（外形は W × D × H）．"""
    x0, y0, z0 = o
    x1, y1, z1 = x0 + W, y0 + D, z0 + H
    return [_box((x0, y0, z0), (x1, y1, z0 + s)),                   # 床
            _box((x0, y0, z1 - s), (x1, y1, z1)),                   # 屋根
            _box((x0, y0, z0 + s), (x1, y0 + s, z1 - s)),           # 南
            _box((x1 - s, y0 + s, z0 + s), (x1, y1 - s, z1 - s)),   # 東
            _box((x0, y1 - s, z0 + s), (x1, y1, z1 - s)),           # 北
            _box((x0, y0 + s, z0 + s), (x0 + s, y1 - s, z1 - s))]   # 西


def grid_walls(o, W=80.0, D=50.0, H=30.0):
    """十字に交わる壁：X 方向の長い壁 2 枚と Y 方向の短い壁 2 枚．"""
    x0, y0, z0 = o
    out = []
    for y in (15.0, 35.0):
        out.append(plate([(x0, y0 + y, z0), (x0 + W, y0 + y, z0), (x0 + W, y0 + y, z0 + H), (x0, y0 + y, z0 + H)]))
    for x in (25.0, 55.0):
        out.append(plate([(x0 + x, y0, z0), (x0 + x, y0 + D, z0), (x0 + x, y0 + D, z0 + H), (x0 + x, y0, z0 + H)]))
    return out


def window(o, W=80.0):
    x0, y0, z0 = o
    return [[(x0 + 20, y0, z0 + 12), (x0 + 60, y0, z0 + 12), (x0 + 60, y0, z0 + 28), (x0 + 20, y0, z0 + 28)]]


def siding(o, y, W=80.0):
    """南の壁の目地（横の線 4 本）．y は線を描く面の位置．"""
    x0, y0, z0 = o
    return [rg.LineCurve(rg.Point3d(x0, y0 + y, z0 + z), rg.Point3d(x0 + W, y0 + y, z0 + z)) for z in (8, 16, 24, 32)]


def house_at(o, scale):
    """実寸の家を，縮尺 1/scale にしたとき o に来る位置に置く．"""
    import ghtest
    xf = rg.Transform.Translation(o[0] * scale, o[1] * scale, 0)
    out = []
    for b in ghtest.house():
        b.Transform(xf)
        out.append(b)
    return out


# ------------------------------------------------------------------ サンプルの定義
def studies():
    box = dict(W=80.0, D=50.0, H=40.0)
    S = []
    S.append(dict(
        name="01_mode", title="mode：入力の形",
        intro="同じ 80 × 50 × 40 mm の箱を，面・板厚つきのソリッド・閉じたボリュームの 3 通りで描いた．板厚 3 mm．\n"
              "auto は入力ごとに形を見分ける．外形の寸法の違いに注目する．",
        variants=[
            dict(label="面（surface）", geo=lambda o: box_faces(o), board=dict(t=3.0, mode="auto"),
                 desc="壁・床・屋根を 1 枚ずつの面で描いた．面が板の中心になる（side = center）ので，"
                      "外形は 80 + 3 = 83 mm になる．"),
            dict(label="ソリッド（solid）", geo=lambda o: box_solids(o), board=dict(t=3.0, mode="auto"),
                 desc="板を厚さ 3 mm の直方体で描いた．直方体の厚さがそのまま板厚になる（t は使わない）．"
                      "外形は描いたとおり 80 mm．"),
            dict(label="ボリューム（volume）", geo=lambda o: box_volume(o), board=dict(t=3.0, mode="auto"),
                 desc="建物の外形の塊（ボリューム）を 1 つの閉じた立体で描いた．外皮の各面の内側に板厚を付けるので，"
                      "外形は描いたとおり 80 mm．"),
            dict(label="mode = surface に固定", geo=lambda o: box_volume(o), board=dict(t=3.0, mode="surface"),
                 desc="左と同じ閉じた立体を，mode で surface に固定した．面として扱うので外形は 83 mm になる．"
                      "auto の見分けが意図と違うときに使う．"),
        ],
        check=lambda m: _dims_x(m, [83, 80, 80, 83]) and [x["kind"] for x in m] == ["surface", "solid", "volume", "surface"]))
    S.append(dict(
        name="02_side", title="side：面に板厚を付ける位置",
        intro="上の開いた箱（床と壁 4 枚）を面で描いた．面の法線は外向き（Rhino の Dir で確かめられる）．板厚 3 mm．\n"
              "描いた面（橙）と板の位置の関係に注目する．",
        variants=[
            dict(label="side = center", geo=lambda o: box_faces(o, top=False), board=dict(t=3.0, side="center"),
                 show_input=True, desc="面が板厚の中心になる．外形は 80 + 3 = 83 mm．壁の芯で描いた図面に合う．"),
            dict(label="side = front", geo=lambda o: box_faces(o, top=False), board=dict(t=3.0, side="front"),
                 show_input=True, desc="面の法線の側（この例では外側）に板厚を付ける．外形は 80 + 6 = 86 mm．"
                                       "内法（うちのり）で描いたときに使う．"),
            dict(label="side = back", geo=lambda o: box_faces(o, top=False), board=dict(t=3.0, side="back"),
                 show_input=True, desc="法線の反対側（この例では内側）に板厚を付ける．外形は描いたとおり 80 mm．"
                                       "外形で描いたときに使う．"),
        ],
        check=lambda m: _dims_x(m, [83, 86, 80])))
    S.append(dict(
        name="03_t", title="t：板厚",
        intro="同じ開いた箱を，板厚だけ変えて板にした．板厚は欠き取る長さ，角の広げ方，ほぞの幅，シートの分け方に効く．\n"
              "下の配置で，部材の形が板厚で変わることを確かめる．",
        variants=[
            dict(label="t = 1 mm", geo=lambda o: box_faces(o, top=False), board=dict(t=1.0),
                 desc="外形は 80 + 1 = 81 mm．壁は床に 1 mm だけ載る．"),
            dict(label="t = 3 mm", geo=lambda o: box_faces(o, top=False), board=dict(t=3.0),
                 desc="外形は 83 mm．壁の高さは床の板厚の半分（1.5 mm）だけ短くなる．"),
            dict(label="t = 7 mm", geo=lambda o: box_faces(o, top=False), board=dict(t=7.0),
                 desc="外形は 87 mm．厚い板ほど，壁の高さと長さが大きく変わる．"),
            dict(label="t = 5, 2（床 5 mm，壁 2 mm）", geo=lambda o: box_faces(o, top=False), board=dict(t_list="5\n2"),
                 desc="t に G と同じ順の数のリストをつなぐと，入力ごとに板厚を変えられる（足りない分は最後の値）．"
                      "G は床，南，東，北，西の順なので，床が 5 mm，壁が 2 mm．板厚ごとに別のシートになる．"),
        ],
        check=lambda m: _dims_x(m, [81, 83, 87, 82]) and [x["nsheets"] for x in m] == [1, 1, 1, 2]))
    S.append(dict(
        name="04_scale", title="scale：縮尺",
        intro="実寸（mm）で描いた家（幅 10 m，奥行 6 m，高さ 3 m）を，縮尺だけ変えて板にした．板厚はどれも 2 mm．\n"
              "板厚は模型の寸法なので，縮尺が小さいほど壁が相対的に厚くなる．",
        spacing=640, sheet=(594.0, 420.0), sheet_gap=60,
        variants=[
            dict(label="1/50（scale = 50）", geo=lambda o: house_at(o, 50), board=dict(t=2.0, scale=50.0),
                 desc="幅 10 m → 200 mm．外形は 200 + 2 = 202 mm．"),
            dict(label="1/100（scale = 100）", geo=lambda o: house_at(o, 100), board=dict(t=2.0, scale=100.0),
                 desc="幅 10 m → 100 mm．外形は 102 mm．"),
            dict(label="1/200（scale = 200）", geo=lambda o: house_at(o, 200), board=dict(t=2.0, scale=200.0),
                 desc="幅 10 m → 50 mm．外形は 52 mm．壁の厚さ 2 mm は実寸の 400 mm にあたる．"),
        ],
        check=lambda m: _dims_x(m, [202, 102, 52])))
    tall = dict(W=80.0, D=40.0, H=60.0)
    S.append(dict(
        name="05_rule", title="rule と prio：突き付けでどの板を勝たせるか", tags=True,
        intro="80 × 40 × 60 mm の閉じた箱を 6 枚の面で描いた（板の番号は 1 床，2 屋根，3 南，4 東，5 北，6 西）．板厚 3 mm．\n"
              "勝つ板は端まで通り，負ける板は相手の板厚の分だけ短くなる．下の配置で部材の寸法を比べる．",
        variants=[
            dict(label="rule = floor", geo=lambda o: box_faces(o, **tall), board=dict(t=3.0), joint=dict(rule="floor"),
                 desc="水平の板（床と屋根）が勝つ．壁は床と屋根の間に納まる．壁どうしは面積の大きい長い壁が勝つ．"),
            dict(label="rule = wall", geo=lambda o: box_faces(o, **tall), board=dict(t=3.0), joint=dict(rule="wall"),
                 desc="鉛直の板（壁）が勝つ．床と屋根は壁の内側に納まる．"),
            dict(label="rule = order", geo=lambda o: box_faces(o, **tall), board=dict(t=3.0), joint=dict(rule="order"),
                 desc="入力の順（G の順：床，屋根，南，東，北，西）に勝つ．東の壁は南に負け，北に勝つ．"),
            dict(label="rule = area", geo=lambda o: box_faces(o, **tall), board=dict(t=3.0), joint=dict(rule="area"),
                 desc="面積の大きい板が勝つ．この箱では長い壁（80 × 60）＞床・屋根（80 × 40）＞短い壁（40 × 60）．"),
            dict(label="floor ＋ prio（屋根だけ 0）", geo=lambda o: box_faces(o, **tall), board=dict(t=3.0),
                 joint=dict(rule="floor", prio="1\n0\n1\n1\n1\n1"),
                 desc="prio に板ごとの数（板の番号の順）をつなぐと，rule より先に効く．屋根だけ 0 にしたので，"
                      "屋根が壁の内側に落とし込みになる（取り外せる屋根）．"),
        ],
        check=lambda m: len(set(tuple(x["parts"]) for x in m)) == 5))
    S.append(dict(
        name="06_cross", title="cross：十字に交わる板",
        intro="長い壁 2 枚（80 mm）と短い壁 2 枚（50 mm）が井桁に交わる．板厚 3 mm．短い壁が負ける（面積が小さい）．",
        variants=[
            dict(label="cross = split", geo=lambda o: grid_walls(o), board=dict(t=3.0), joint=dict(cross="split"),
                 desc="負ける板（短い壁）を，勝つ板の厚さの分で切って分ける．短い壁は 3 枚ずつになる（板は 8 枚）．"),
            dict(label="cross = halve", geo=lambda o: grid_walls(o), board=dict(t=3.0), joint=dict(cross="halve"),
                 desc="相欠き．負ける板は上から，勝つ板は下から，高さの半分まで溝を切って差し込む（板は 4 枚のまま）．"
                      "溝の幅は相手の板厚＋clr．"),
        ],
        check=lambda m: [x["nboards"] for x in m] == [8, 4]))
    S.append(dict(
        name="07_tabs", title="tabs，tw，tn，clr：ほぞ",
        intro="上の開いた箱（床と壁 4 枚）．板厚 3 mm．突き付けの接合に，負ける板からほぞを出し，勝つ板にほぞ穴をあける．\n"
              "スライダーを動かして，ほぞの幅・数・すき間を変えてみる．",
        variants=[
            dict(label="tabs = False", geo=lambda o: box_faces(o, top=False), board=dict(t=3.0), joint=dict(tabs=False),
                 desc="ほぞなし．突き付けだけ．"),
            dict(label="tabs = True（自動）", geo=lambda o: box_faces(o, top=False), board=dict(t=3.0), joint=dict(tabs=True),
                 desc="tw と tn を省くと，ほぞの幅は板厚の 2.5 倍（3 mm なら 7.5 mm），数は長さ 4 × tw に 1 個．"),
            dict(label="tw = 12，tn = 1", geo=lambda o: box_faces(o, top=False), board=dict(t=3.0),
                 joint=dict(tabs=True, tw=12.0, tn=1),
                 desc="幅 12 mm のほぞを 1 か所に 1 個．"),
            dict(label="tn = 3，clr = 0.3", geo=lambda o: box_faces(o, top=False), board=dict(t=3.0),
                 joint=dict(tabs=True, tn=3, clr=0.3),
                 desc="1 か所に 3 個．clr はほぞ穴のすき間（片側）．レーザーの切り幅やボードの厚さのばらつきに合わせて広げる．"),
        ],
        check=lambda m: m[0]["tabs"] == 0 and all(x["tabs"] > 0 for x in m[1:]) and m[2]["tabs"] < m[1]["tabs"] < m[3]["tabs"]))
    S.append(dict(
        name="08_score", title="score と色：切り込み線",
        intro="南の壁（窓あき）に目地の線を 4 本描いた．板厚 3 mm，面は板の中心（side = center）．\n"
              "線を描いた面が上になるように部材を並べる．線は窓とほぞ穴の上では切れる．",
        variants=[
            dict(label="外側の面に描いた線", geo=lambda o: box_faces(o, top=False, south_holes=window(o)),
                 scores=lambda o: siding(o, -1.5), board=dict(t=3.0), joint=dict(tabs=True), export=dict(),
                 desc="壁の外側の面（y = −1.5）に描いた．外側を上にして並べる．DXF の色は切断線が赤，切り込み線が青（既定）．"),
            dict(label="内側の面に描いた線", geo=lambda o: box_faces(o, top=False, south_holes=window(o)),
                 scores=lambda o: siding(o, 1.5), board=dict(t=3.0), joint=dict(tabs=True),
                 export=dict(cutcol=(0, 0, 0), scorecol=(0, 160, 0)),
                 desc="壁の内側の面（y = +1.5）に描いた．部材を裏返して内側を上にする（窓の位置が左右で入れ替わる．"
                      "鏡像ではない）．DXF の色を切断線は黒，切り込み線は緑に変えた．"),
        ],
        check=lambda m: m[0]["nsc"] == m[1]["nsc"] >= 6 and [x["score_up"] for x in m] == [[1], [-1]]))
    house = dict(t=2.0, scale=100.0)
    S.append(dict(
        name="09_layout", title="W，H，margin，gap，rot：シートへの配置",
        intro="実寸で描いた家（00_house と同じ）を 1/100，板厚 2 mm で板にし，並べ方だけ変えた．\n"
              "部材は外接長方形で詰める．入らない部材があるとエラーになる．",
        spacing=760, sheet_gap=40,
        variants=[
            dict(label="A4（297 × 210）", geo=lambda o: house_at(o, 100), board=house,
                 layout=dict(W=297.0, H=210.0),
                 desc="W と H はシート（ボードや加工機の作業範囲）の寸法．margin（縁の余白）5，gap（部材のすき間）3 が既定．"),
            dict(label="小さいシート（200 × 120）", geo=lambda o: house_at(o, 100), board=house,
                 layout=dict(W=200.0, H=120.0),
                 desc="1 枚に入りきらなければシートを増やし，右に並べる．DXF はシートごとに 1 つのファイルになる．"),
            dict(label="margin = 15，gap = 10", geo=lambda o: house_at(o, 100), board=house,
                 layout=dict(W=297.0, H=210.0, margin=15.0, gap=10.0),
                 desc="縁の余白と部材のすき間を広げた．レーザーの焦げや，ボードの縁の傷みを避けたいときに広げる．"),
            dict(label="rot = False", geo=lambda o: house_at(o, 100), board=house,
                 layout=dict(W=297.0, H=210.0, rot=False),
                 desc="部材を 90° 回して置かない．ボードの目（向き）をそろえたいときに使う．回せない分，詰め方が粗くなる．"),
        ],
        check=lambda m: m[1]["nsheets"] > 1 and all(x["nboards"] == 7 for x in m)))
    return S


def _dims_x(m, want):
    return all(abs(x["dims"][0] - w) < 0.01 for x, w in zip(m, want)) and len(m) == len(want)


# ------------------------------------------------------------------ GH の部品
def _layout(obj):
    try:
        obj.Attributes.ExpireLayout()
        obj.Attributes.PerformLayout()
    except Exception:
        pass


def panel(cv, text, x, y, w=300, h=140, color=(255, 250, 220), split=False):
    from Grasshopper.Kernel.Special import GH_Panel
    p = GH_Panel()
    p.CreateAttributes()
    p.NickName = ""
    p.UserText = text
    try:
        p.Properties.Colour = sd.Color.FromArgb(255, *color)
        p.Properties.Multiline = not split          # split：1 行を 1 つの値として出す
    except Exception:
        pass
    try:                                            # 説明は左寄せで読みやすく
        p.Properties.Alignment = GH_Panel.Alignment.Left
    except Exception as e:
        print("panel alignment:", e)
    p.Attributes.Pivot = sd.PointF(x, y)
    p.Attributes.Bounds = sd.RectangleF(x, y, w, h)
    cv.doc.AddObject(p, False)
    return p


def scribble(cv, text, x, y, size=18.0):
    from Grasshopper.Kernel.Special import GH_Scribble
    s = GH_Scribble()
    s.CreateAttributes()
    s.Text = text
    s.Font = sd.Font("Yu Gothic UI", size, sd.FontStyle.Bold)
    s.Attributes.Pivot = sd.PointF(x, y)
    cv.doc.AddObject(s, False)
    return s


def place(cv, file, x, y):
    comp = cv.f.make(file)
    return cv._place(comp, x, y)


def _left_of(comp, key, obj, cv):
    """入力 key の左に obj を置き（右端をコンポーネントの左 15 にそろえる），つなぐ．"""
    _layout(comp)
    p = cv.param(comp, key)
    left = comp.Attributes.Bounds.Left
    obj.Attributes.Pivot = sd.PointF(left - 200, p.Attributes.Bounds.Top)
    _layout(obj)
    dx = (left - 15) - obj.Attributes.Bounds.Right
    obj.Attributes.Pivot = sd.PointF(obj.Attributes.Pivot.X + dx, obj.Attributes.Pivot.Y)
    _layout(obj)
    cv.doc.AddObject(obj, False)
    p.AddSource(obj)
    return obj


def slider(cv, comp, key, lo, hi, val, dec=1, integer=False):
    from Grasshopper.Kernel.Special import GH_NumberSlider
    from Grasshopper.GUI.Base import GH_SliderAccuracy
    s = GH_NumberSlider()
    s.CreateAttributes()
    s.Slider.Minimum = System.Decimal(lo)
    s.Slider.Maximum = System.Decimal(hi)
    s.Slider.Type = GH_SliderAccuracy.Integer if integer else GH_SliderAccuracy.Float
    s.Slider.DecimalPlaces = 0 if integer else dec
    s.SetSliderValue(System.Decimal(val))
    s.NickName = key
    return _left_of(comp, key, s, cv)


def toggle(cv, comp, key, value):
    from Grasshopper.Kernel.Special import GH_BooleanToggle
    tg = GH_BooleanToggle()
    tg.CreateAttributes()
    tg.Value = bool(value)
    tg.NickName = key
    return _left_of(comp, key, tg, cv)


def text_tag(cv, text, pt, x, y, log):
    """Rhino の画面に出す見出し（GH の Text Tag）．"""
    import Grasshopper
    prox = [p for p in Grasshopper.Instances.ComponentServer.ObjectProxies
            if p.Desc.Name == "Text Tag" and p.Desc.Category == "Display"]
    if not prox:
        log("  Text Tag not found")
        return None
    tt = prox[0].CreateInstance()
    cv._place(tt, x, y)
    cv.set(tt, 0, rg.Point3d(*pt))
    cv.set(tt, 1, text)
    return tt


def group(cv, members, title, color=(70, 200, 200, 200)):
    from Grasshopper.Kernel.Special import GH_Group
    g = GH_Group()
    g.CreateAttributes()
    g.NickName = title
    g.Colour = sd.Color.FromArgb(*color)
    for m in members:
        if m is not None:
            g.AddObject(m.InstanceGuid)
    cv.doc.AddObject(g, False)
    try:
        from Grasshopper.Kernel import GH_Arrange
        cv.doc.ArrangeObject(g, GH_Arrange.MoveToBack)
    except Exception:
        pass
    g.ExpireCaches()
    return g


def groups_of(cv, obj):
    from Grasshopper.Kernel.Special import GH_Group
    return [g for g in cv.doc.Objects if isinstance(g, GH_Group) and obj.InstanceGuid in list(g.ObjectIDs)]


def run_pending(cv):
    km = sys.modules["kamikiri.gh"]
    for d, make in list(km._pending):
        if str(d.DocumentID) == str(cv.doc.DocumentID):
            make(d)
            km._pending.remove((d, make))


def choose(cv, comp, key, value):
    """入力 key の Value List，Toggle，色見本の値を選ぶ．自動で付いていなければ（t，run，cutcol，scorecol のほか）作ってつなぐ．"""
    src = cv.source_of(comp, key)
    if src is None:
        km = sys.modules["kamikiri.gh"]
        _left_of(comp, key, km.make_widget(key), cv)
        src = cv.source_of(comp, key)
    if hasattr(src, "SwatchColour"):
        src.SwatchColour = sd.Color.FromArgb(255, *value)
    elif not hasattr(src, "ListItems"):         # Boolean Toggle
        src.Value = bool(value)
    else:
        items = [it.Name for it in src.ListItems]
        if key == "t":
            idx = T_ITEMS.index(float(value))
        else:
            idx = items.index(value)
        src.SelectItem(idx)
    src.ExpireSolution(False)


# ------------------------------------------------------------------ 1 つのサンプル
def extent(st):
    """Rhino の上でのサンプルの広がり：(模型の奥行き, シートの高さの最大)．"""
    depth = 0.0
    for v in st["variants"]:
        bb = rg.BoundingBox.Empty
        for g in v["geo"]((0.0, 0.0, 0.0)):
            bb.Union(g.GetBoundingBox(True))
        depth = max(depth, (bb.Max.Y - bb.Min.Y) / v.get("board", {}).get("scale", 1.0))
    H = st.get("sheet", (220.0, 160.0))[1]
    return depth, max([H] + [v.get("layout", {}).get("H", H) for v in st["variants"]])


def canvas_height(st):
    return 200 + len(st["variants"]) * ROWH


def build(cv, st, log, cy=0.0, by=0.0):
    """サンプル 1 つ分の部品を置く（解くのは後でまとめて）．cy：GH の画面の上端，by：Rhino の上の Y の基準．"""
    sp = st.get("spacing", 260)
    W, H = st.get("sheet", (220.0, 160.0))
    gap = st.get("sheet_gap", 40)
    depth, _ = extent(st)
    st["_head"] = [scribble(cv, st["title"], COL["desc"], cy + 20, 20.0),
                   panel(cv, st["intro"], COL["desc"], cy + 60, 1150, 60, color=(235, 245, 255)),
                   text_tag(cv, st["title"], (0.0, by + depth + 25, 0.0), COL["desc"] + 1180, cy + 70, log)]
    st["_head"] = [x for x in st["_head"] if x is not None]
    rows = []
    for k, v in enumerate(st["variants"]):
        y = cy + 200 + k * ROWH
        o = (k * sp, by, 0.0)
        r = dict(v=v, o=o)
        # コンポーネントは Pivot より 60 ほど上から描かれるので，パネルの上端をそれにそろえる
        r["desc"] = panel(cv, v["label"] + "\n\n" + v["desc"], COL["desc"], y - 60, 300, 180)
        r["geo"] = cv.brep_param(v["geo"](o), "G", COL["geo"], y - 20)
        if not v.get("show_input"):
            r["geo"].Hidden = True
        r["board"] = place(cv, "KK_Board", COL["board"], y)
        r["board"].Hidden = True
        cv.wire(r["geo"], None, r["board"], "G")
        if v.get("scores"):
            r["score"] = cv.curve_param(v["scores"](o), "score", COL["geo"], y + 30)
            cv.wire(r["score"], None, r["board"], "score")
        b = v.get("board", {})
        if "t_list" in b:
            r["tpanel"] = panel(cv, b["t_list"], COL["geo"], y + 30, 60, 40, split=True)
            r["tpanel"].NickName = "t"
            cv.param(r["board"], "t").AddSource(r["tpanel"])
        r["joint"] = place(cv, "KK_Joint", COL["joint"], y)
        cv.wire(r["board"], "B", r["joint"], "B")
        j = v.get("joint", {})
        if "prio" in j:
            r["ppanel"] = panel(cv, j["prio"], COL["board"] + 170, y + 30, 50, 95, split=True)
            r["ppanel"].NickName = "prio"
            cv.param(r["joint"], "prio").AddSource(r["ppanel"])
        r["layout"] = place(cv, "KK_Layout", COL["layout"], y)
        cv.wire(r["joint"], "J", r["layout"], "B")
        cv.set(r["layout"], "origin", rg.Point3d(o[0], by - gap - v.get("layout", {}).get("H", H), 0))
        r["info"] = panel(cv, "", COL["info"], y - 60, 330, 180, color=(245, 245, 245))
        r["info"].AddSource(cv.param(r["joint"], "info", output=True))
        r["info"].AddSource(cv.param(r["layout"], "info", output=True))
        if "export" in v:
            r["export"] = place(cv, "KK_Export", COL["info"] + 540, y)
            cv.wire(r["layout"], "L", r["export"], "L")
        bb = rg.BoundingBox.Empty
        for g in v["geo"](o):
            bb.Union(g.GetBoundingBox(True))
        sc = b.get("scale", 1.0)
        top = rg.Point3d((bb.Min.X + bb.Max.X) / 2.0 / sc, bb.Min.Y / sc - 18, bb.Min.Z / sc)   # 手前の床の高さ
        r["label_pt"] = top
        r["tag"] = text_tag(cv, v["label"], (top.X, top.Y, top.Z), COL["geo"], y + 85, log)
        rows.append(r)
    return rows


def configure(cv, st, rows):
    """解いた後：自動で付いた選択肢の値を選び，スライダーを付け，行とサンプルをグループにまとめる．"""
    W, H = st.get("sheet", (220.0, 160.0))
    for r in rows:
        v = r["v"]
        b, j = v.get("board", {}), v.get("joint", {})
        for key in ("t", "mode", "side"):
            if key in b:
                choose(cv, r["board"], key, b[key])
        if "scale" in b:
            slider(cv, r["board"], "scale", 1, 500, b["scale"], integer=True)
        for key in ("rule", "cross", "tabs"):
            if key in j:
                choose(cv, r["joint"], key, j[key])
        if "tw" in j:
            slider(cv, r["joint"], "tw", 3, 20, j["tw"], dec=1)
        if "tn" in j:
            slider(cv, r["joint"], "tn", 0, 5, j["tn"], integer=True)
        if "clr" in j:
            slider(cv, r["joint"], "clr", 0, 0.5, j["clr"], dec=2)
        lay = v.get("layout", {})
        slider(cv, r["layout"], "W", 50, 1000, lay.get("W", W), integer=True)
        slider(cv, r["layout"], "H", 50, 1000, lay.get("H", H), integer=True)
        if "margin" in lay:
            slider(cv, r["layout"], "margin", 0, 30, lay["margin"], integer=True)
        if "gap" in lay:
            slider(cv, r["layout"], "gap", 0, 20, lay["gap"], integer=True)
        if "rot" in lay:
            toggle(cv, r["layout"], "rot", lay["rot"])
        e = v.get("export")
        if e is not None:
            for key in ("cutcol", "scorecol"):
                if key in e:
                    choose(cv, r["export"], key, e[key])
        # 行をまとめるグループ（見出し = 変えた値）．スライダーなどはコンポーネントのグループに入れる
        main = set(str(x.InstanceGuid) for x in (r["geo"], r["board"], r["joint"], r["layout"], r.get("score"),
                                                  r.get("tpanel"), r.get("ppanel")) if x is not None)
        mem = [r["desc"], r["geo"], r.get("score"), r.get("tpanel"), r.get("ppanel"), r["info"], r.get("tag")]
        for c in (r["board"], r["joint"], r["layout"], r.get("export")):
            if c is None:
                continue
            gs = groups_of(cv, c)
            extra = []
            for p in c.Params.Input:
                for s in p.Sources:
                    obj = s.Attributes.GetTopLevel.DocObject
                    if str(obj.InstanceGuid) not in main:
                        extra.append(obj)
            if gs:
                have = set(str(x) for x in gs[0].ObjectIDs)
                for obj in extra:
                    if str(obj.InstanceGuid) not in have:
                        gs[0].AddObject(obj.InstanceGuid)
                gs[0].ExpireCaches()
                mem += gs
            else:
                mem += [c] + extra
        r["group"] = group(cv, mem, v["label"], color=ROW_COLOR)
    # サンプル全体の大きなグループ（見出し = サンプルの題）．行のグループもこの中に入る
    # 入れ子のグループの中身も直接の要素にする（外のグループを動かせば全部が動く）
    mem, seen = list(st["_head"]), set()
    todo = [r["group"] for r in rows]
    while todo:
        g = todo.pop()
        if str(g.InstanceGuid) in seen:
            continue
        seen.add(str(g.InstanceGuid))
        mem.append(g)
        for gid in g.ObjectIDs:
            o = cv.doc.FindObject(gid, True)
            if o is None:
                continue
            if hasattr(o, "ObjectIDs"):
                todo.append(o)
            elif str(o.InstanceGuid) not in seen:
                seen.add(str(o.InstanceGuid))
                mem.append(o)
    st["_group"] = group(cv, mem, st["title"], color=STUDY_COLOR)


def metrics(cv, r):
    G = sys.modules["kamikiri.gh"]

    def vals(comp, key):
        return [G.unwrap(g) for g in cv.out(comp, key)]

    J = vals(r["joint"], "J")
    S = vals(r["joint"], "S")
    bb = rg.BoundingBox.Empty
    for s in S:
        bb.Union(s.GetBoundingBox(True))
    dims = (round(bb.Max.X - bb.Min.X, 3), round(bb.Max.Y - bb.Min.Y, 3), round(bb.Max.Z - bb.Min.Z, 3)) if bb.IsValid else (0, 0, 0)
    parts = []
    for b in J:
        cb = b.flat()[0].GetBoundingBox(True)
        w, h = cb.Max.X - cb.Min.X, cb.Max.Y - cb.Min.Y
        parts.append((round(max(w, h), 2), round(min(w, h), 2)))
    info = [str(x) for x in vals(r["joint"], "info") + vals(r["layout"], "info")]
    binfo = [str(x) for x in vals(r["board"], "info")]
    tabs = 0
    for s in info:
        mm = re.search(r"ほぞ (\d+) 個", s)
        if mm:
            tabs = int(mm.group(1))
    L = vals(r["layout"], "L")
    kinds = sorted(set(b.kind for b in J))
    return dict(dims=dims, parts=sorted(parts), info=info, binfo=binfo, tabs=tabs, nboards=len(J),
                nsheets=len(L[0].sheets) if L and L[0] is not None else 0,
                nsc=len(vals(r["joint"], "Sc")), score_up=[b.score_up for b in J if b.scores],
                kind=kinds[0] if len(kinds) == 1 else "/".join(kinds),
                slabs=S, sc3d=vals(r["joint"], "Sc"),
                cuts=[G.unwrap(c) for c in cv.out(r["layout"], "C")],
                scs=[G.unwrap(c) for c in cv.out(r["layout"], "Sc")],
                frames=vals(r["layout"], "F"),
                horiz=[abs(b.plane.ZAxis.Z) > 0.99 for b in J],
                tags3d=vals(r["joint"], "tag"), tags2d=vals(r["layout"], "tag"),
                inputs=[G.unwrap(g) for g in r["geo"].VolatileData.AllData(True)] if r["v"].get("show_input") else [])


# ------------------------------------------------------------------ 画像
TW, TH3, TH2 = 440, 330, 300      # 画像の 1 列の幅，3D の高さ，配置の高さ
HEAD, LAB = 56, 40


def _same_size_boxes(bbs, pad=1.12):
    """どの列も同じ縮尺で写すため，いちばん大きい箱の大きさで，各列の中心に箱を作る．"""
    hx = max(b.Max.X - b.Min.X for b in bbs) * pad / 2.0
    hy = max(b.Max.Y - b.Min.Y for b in bbs) * pad / 2.0
    hz = max(b.Max.Z - b.Min.Z for b in bbs) * pad / 2.0
    out = []
    for b in bbs:
        c = b.Center
        out.append(rg.BoundingBox(rg.Point3d(c.X - hx, c.Y - hy, c.Z - hz), rg.Point3d(c.X + hx, c.Y + hy, c.Z + hz)))
    return out


def draw_plan(m, box, size, tags):
    """シートの配置（平面）を System.Drawing で描く．Rhino の画面を写すと線の一部が黒く写ることがあるため．"""
    W, H = size
    pad = 12
    s = min((W - 2 * pad) / (box.Max.X - box.Min.X), (H - 2 * pad) / (box.Max.Y - box.Min.Y))
    ox = pad + ((W - 2 * pad) - s * (box.Max.X - box.Min.X)) / 2.0
    oy = pad + ((H - 2 * pad) - s * (box.Max.Y - box.Min.Y)) / 2.0

    def xy(p):
        return sd.PointF(float(ox + s * (p.X - box.Min.X)), float(H - oy - s * (p.Y - box.Min.Y)))

    bmp = sd.Bitmap(W, H)
    g = sd.Graphics.FromImage(bmp)
    g.Clear(sd.Color.White)
    g.SmoothingMode = sd.Drawing2D.SmoothingMode.AntiAlias

    def poly(c, pen):
        if c is None:
            return
        pl = c.ToPolyline(0.01, 0.05, 0.0, 0.0)
        if pl is None:
            return
        pts = [xy(pl.Point(i)) for i in range(pl.PointCount)]
        if len(pts) >= 2:
            g.DrawLines(pen, System.Array[sd.PointF](pts))

    for c in m["frames"]:
        poly(c, sd.Pen(sd.Color.FromArgb(150, 150, 150), 1.0))
    for c in m["cuts"]:
        poly(c, sd.Pen(sd.Color.FromArgb(220, 0, 0), 1.2))
    for c in m["scs"]:
        poly(c, sd.Pen(sd.Color.FromArgb(0, 0, 230), 1.2))
    if tags:
        f = sd.Font("Segoe UI", 8.0, sd.FontStyle.Bold)
        for d in m["tags2d"]:
            p = xy(d.Point)
            g.FillEllipse(sd.Brushes.DimGray, p.X - 8, p.Y - 8, 16, 16)
            sz = g.MeasureString(d.Text, f)
            g.DrawString(d.Text, f, sd.Brushes.White, p.X - sz.Width / 2.0, p.Y - sz.Height / 2.0)
    g.Dispose()
    return bmp


def shot(path, st, rows, ms, log):
    """変えた値ごとに 1 列．上：板の 3D（軸測投影），下：シートの配置（平面図）．どの列も同じ縮尺．"""
    doc = Rhino.RhinoDoc.ActiveDoc
    doc.ModelUnitSystem = Rhino.UnitSystem.Millimeters
    view = doc.Views.ActiveView
    vp = view.ActiveViewport
    view.Maximized = True
    for k in ("ConstructionGridVisible", "ConstructionAxesVisible", "WorldAxesVisible"):
        try:
            setattr(vp, k, False)
        except Exception:
            pass

    def attr(rgb):
        a = Rhino.DocObjects.ObjectAttributes()
        a.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
        a.ObjectColor = sd.Color.FromArgb(*rgb)
        return a

    def capture(objs, box, size, top):
        ids = []
        for kind, g, rgb in objs:
            if kind == "brep":
                ids.append(doc.Objects.AddBrep(g, attr(rgb)))
            elif kind == "curve":
                ids.append(doc.Objects.AddCurve(g, attr(rgb)))
            else:
                d = rg.TextDot(g.Text, g.Point)
                d.FontHeight = 12
                ids.append(doc.Objects.AddTextDot(d, attr(rgb)))
        if top:
            vp.SetProjection(Rhino.Display.DefinedViewportProjection.Top, "Top", False)
            vp.DisplayMode = Rhino.Display.DisplayModeDescription.FindByName("Wireframe")
        else:
            vp.SetProjection(Rhino.Display.DefinedViewportProjection.Perspective, "Perspective", False)
            vp.ChangeToParallelProjection(True)
            vp.DisplayMode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
            c = box.Center
            vp.SetCameraLocations(c, rg.Point3d(c.X - 600, c.Y - 1000, c.Z + 750))
        vp.ZoomBoundingBox(box)
        doc.Views.Redraw()
        if os.environ.get("KAMIKIRI_PROBE"):
            mine = set(str(i) for i in ids)
            others = [o for o in doc.Objects if str(o.Id) not in mine]
            cols = {}
            for i in ids:
                o = doc.Objects.FindId(i)
                if o is not None:
                    k = (o.ObjectType.ToString(), str(o.Attributes.DrawColor(doc)), str(o.Attributes.Mode))
                    cols[k] = cols.get(k, 0) + 1
            log("    probe: others", len(others), [o.ObjectType.ToString() for o in others][:5], "mine", cols)
        mode = Rhino.Display.DisplayModeDescription.FindByName("Wireframe" if top else "Shaded")
        bmp = view.CaptureToBitmap(sd.Size(*size), mode)        # 表示の設定によらず，この表示で写す
        for i in ids:
            doc.Objects.Delete(i, True)
        return bmp

    tags = st.get("tags", False)
    b3 = []
    for m in ms:
        bb = rg.BoundingBox.Empty
        for s in m["slabs"]:
            bb.Union(s.GetBoundingBox(True))
        b3.append(bb)
    b2 = []
    for m in ms:
        bb = rg.BoundingBox.Empty
        for f in m["frames"]:
            bb.Union(f.GetBoundingBox(True))
        b2.append(bb)
    n = len(rows)
    out = sd.Bitmap(TW * n, HEAD + LAB + TH3 + TH2)
    g = sd.Graphics.FromImage(out)
    g.Clear(sd.Color.White)
    g.TextRenderingHint = sd.Text.TextRenderingHint.AntiAlias
    g.DrawString(st["title"], sd.Font("Yu Gothic UI", 17.0, sd.FontStyle.Bold), sd.Brushes.Black, sd.PointF(14, 12))
    font = sd.Font("Yu Gothic UI", 12.5, sd.FontStyle.Bold)
    for k, (r, m, box3, box2) in enumerate(zip(rows, ms, _same_size_boxes(b3), _same_size_boxes(b2))):
        objs = [("brep", s, HORIZ_COLOR if h else BOARD_COLOR) for s, h in zip(m["slabs"], m["horiz"])] + \
               [("curve", c, (0, 0, 230)) for c in m["sc3d"]] + \
               [("curve", e, (235, 120, 0)) for s in m["inputs"] for e in s.DuplicateEdgeCurves()] + \
               ([("dot", d, (60, 60, 60)) for d in m["tags3d"]] if tags else [])
        a = capture(objs, box3, (TW, TH3), False)
        b = draw_plan(m, box2, (TW, TH2), tags)
        x = TW * k
        g.DrawImage(a, x, HEAD + LAB)
        g.DrawImage(b, x, HEAD + LAB + TH3)
        g.DrawString(r["v"]["label"], font, sd.Brushes.Black, sd.RectangleF(x + 10, HEAD + 6, TW - 20, LAB))
        if k:
            g.DrawLine(sd.Pens.LightGray, x, HEAD, x, HEAD + LAB + TH3 + TH2)
    g.DrawLine(sd.Pens.LightGray, 0, HEAD + LAB + TH3, TW * n, HEAD + LAB + TH3)
    g.Dispose()
    out.Save(path)
    log("  image:", path)


def rhino_overview(path, ms, log):
    """Rhino の上の全体（平面）．サンプルどうしが重ならないことを確かめる．"""
    doc = Rhino.RhinoDoc.ActiveDoc
    view = doc.Views.ActiveView
    vp = view.ActiveViewport
    ids = []
    bb = rg.BoundingBox.Empty
    for m in ms:
        for s in m["slabs"]:
            ids.append(doc.Objects.AddBrep(s))
            bb.Union(s.GetBoundingBox(True))
        for c in m["frames"] + m["cuts"]:
            ids.append(doc.Objects.AddCurve(c))
            bb.Union(c.GetBoundingBox(True))
    vp.SetProjection(Rhino.Display.DefinedViewportProjection.Top, "Top", False)
    vp.ZoomBoundingBox(bb)
    doc.Views.Redraw()
    view.CaptureToBitmap(sd.Size(1400, 1400), Rhino.Display.DisplayModeDescription.FindByName("Shaded")).Save(path)
    for i in ids:
        doc.Objects.Delete(i, True)
    log("overview:", path, "extent {:.0f} x {:.0f} mm".format(bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y))


def canvas_zoom(doc, path, log, zoom=1.0, center=(1000.0, 300.0)):
    """GH の画面の一部を実寸で写す（文字が読めるか確かめる）．canvas_shot の後に呼ぶ．"""
    import Grasshopper
    canvas = Grasshopper.Instances.ActiveCanvas
    canvas.Document = doc
    vp = canvas.Viewport
    vp.Zoom = float(zoom)
    vp.MidPoint = sd.PointF(*center)
    canvas.Refresh()
    Rhino.RhinoApp.Wait()
    bmp = sd.Bitmap(canvas.Width, canvas.Height)
    canvas.DrawToBitmap(bmp, sd.Rectangle(0, 0, canvas.Width, canvas.Height))
    bmp.Save(path)
    log("  canvas zoom:", path)


# ------------------------------------------------------------------ 実行
def run(root, log):
    import ghtest
    from rhino_gh import Canvas
    pf = ghtest.PluginFactory(log)
    if not all("KK " + n in pf.proxies for n in ("Board", "Joint", "Layout", "Export")):
        log("plugin not loaded: found", list(pf.proxies))
        return False
    import time
    import traceback
    ex = os.path.join(root, "examples")
    os.makedirs(os.path.join(ex, "img"), exist_ok=True)
    only = os.environ.get("KAMIKIRI_SAMPLES")          # 調べもの用：一部だけ作る（例 "02_side,07_tabs"）
    sts = [st for st in studies() if not only or st["name"] in only.split(",")]
    # すべてのサンプルを 1 つの定義に入れる．GH の画面では上から下へ，Rhino の上では奥から手前へ並べる
    cv = Canvas(pf)
    scribble(cv, "Kamikiri サンプル：パラメータごとの違い", COL["desc"], -260, 26.0)
    panel(cv, "サンプルが上から順に並ぶ（大きなグループ 1 つが 1 つのパラメータ）．行ごとに値だけを変えてある．\n"
              "Rhino の画面では，サンプルが奥から手前へ，同じ行の例が左から右へ並ぶ（上が 3D の板，手前がシートの配置）．\n" +
          "\n".join("・" + st["title"] for st in sts),
          COL["desc"], -200, 1150, 60 + 17 * len(sts), color=(255, 240, 200))
    built = []
    cy, by = 0.0, 0.0
    try:
        for i, st in enumerate(sts):
            depth, hmax = extent(st)
            if i:
                by -= depth + 220
            log("==", st["name"], st["title"], "canvas y", cy, "rhino y", round(by, 1))
            built.append((st, build(cv, st, log, cy, by)))
            cy += canvas_height(st) + 140
            by -= st.get("sheet_gap", 40) + hmax
        t0 = time.time()
        cv.solve()
        log("first solve {:.1f} s".format(time.time() - t0))
        run_pending(cv)
        for st, rows in built:
            configure(cv, st, rows)
        t0 = time.time()
        cv.solve()
        log("solve {:.1f} s".format(time.time() - t0))
    except Exception:
        log("  build error:\n" + traceback.format_exc())
        return False
    ok_all = True
    msgs = [x for x in cv.messages() if "Error" in x or "Warning" in x]
    for x in msgs:
        log("  message:", x)
    ok_all &= not [x for x in msgs if "Error" in x]
    all_ms = []
    for st, rows in built:
        log("==", st["name"])
        try:
            ms = [metrics(cv, r) for r in rows]
        except Exception:
            log("  metrics error:\n" + traceback.format_exc())
            ok_all = False
            continue
        for r, m in zip(rows, ms):
            log("  [{}] dims {} boards {} sheets {} tabs {} sc {} up {} kind {}".format(
                r["v"]["label"], m["dims"], m["nboards"], m["nsheets"], m["tabs"], m["nsc"], m["score_up"], m["kind"]))
            log("     parts", m["parts"])
            log("     info", m["binfo"] + m["info"])
        try:
            ok = bool(st["check"](ms))
        except Exception as e:
            log("  check error:", e)
            ok = False
        log("  check ->", "OK" if ok else "NG")
        ok_all &= ok
        all_ms.extend(ms)
        try:
            shot(os.path.join(ex, "img", st["name"] + ".png"), st, rows, ms, log)
        except Exception as e:
            log("  image error:", e)
    try:
        rhino_overview(os.path.join(root, "build", "samples_rhino_top.png"), all_ms, log)
    except Exception as e:
        log("  overview error:", e)
    path = os.path.join(ex, "Kamikiri_samples.gh" if not only else "_partial_samples.gh")
    log("saved:", path, cv.save(path))
    if not only:        # 以前の 1 パラメータ 1 ファイルの版を消す
        for st in sts:
            old = os.path.join(ex, st["name"] + ".gh")
            if os.path.exists(old):
                os.remove(old)
                log("removed:", old)
    # GH の画面の写し（確認用）．GH の文書を開くと Rhino の画面にプレビューが出るので，画像をすべて作ってから行う
    try:
        ghtest.canvas_shot(cv.doc, os.path.join(root, "build", "canvas_samples.png"), log)
        for st, rows in built[:2]:
            y = rows[0]["desc"].Attributes.Bounds.Top
            canvas_zoom(cv.doc, os.path.join(root, "build", "canvas_samples_{}.png".format(st["name"])), log,
                        zoom=0.8, center=(1100.0, y + 120))
        canvas_zoom(cv.doc, os.path.join(root, "build", "canvas_samples_overview.png"), log, zoom=0.12,
                    center=(1100.0, 3000.0))
    except Exception as e:
        log("  canvas shot error:", e)
    house = os.path.join(root, "build", "Kamikiri_example.gh")
    if os.path.exists(house) and not only:
        shutil.copyfile(house, os.path.join(ex, "00_house.gh"))
        log("copied:", os.path.join(ex, "00_house.gh"))
    return ok_all
