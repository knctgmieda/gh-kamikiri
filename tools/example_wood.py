"""事例：2 階建ての軸組木造（Rhino の中で tools\\rhino_build.py の wood から呼ぶ）．

実寸（mm）で描いた切妻屋根の 2 階建て．北・東・西の外壁，1・2 階の床，屋根を面で描き，
南面は壁を張らずに，土台・柱・胴差し・軒桁・筋かいを壁の面の中に細い板として描いて軸組を見せる．
1/50，板厚 2 mm（実寸の 100 mm にあたり，105 角の柱にほぼ合う）．

KK Start と同じ組み立て（wizard.build）で定義を作り，prio で勝ち負けを決める（屋根 > 軸組 > 壁 > 床）．
出力：examples\\01_wood2f.gh，examples\\img\\wood2f.png
"""
import math
import os
import sys

import Rhino.Geometry as rg

W, D = 7280.0, 5460.0           # 桁行（x），梁間（y）．910 のモジュール
H1, H = 2900.0, 5800.0          # 2 階の床の上端，軒の高さ（軒桁の上端）
PITCH, OH = 0.4, 455.0          # 4 寸勾配，軒の出・けらばの出
RIDGE = H + D / 2 * PITCH
SCALE, T = 50.0, 2.0
TREAL = SCALE * T               # 板厚の実寸 100
HT = H - PITCH * TREAL / 2      # 北の壁と軒桁の上端：屋根の下の面に外側の角で接する高さ
DOSA = 360.0                    # 胴差しのせい（2 階の床の板厚を受ける）
FL1 = 405.0                     # 1 階の床の高さ（中心の面）

ANSWERS = {"model": "surface", "side": "center", "scale": "50", "t": "2", "rule": "wall", "cross": "split",
           "tabs": "no", "sheet": "A2", "score": "yes"}
PRIO = {"roof": 3.0, "frame": 2.5, "wall": 2.0, "floor": 1.0}


def _plate(outer, holes=(), out=None):
    import samples
    return samples.plate(outer, holes, out)


def _xz(y, x0, x1, z0, z1):
    return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]


def _yz(x, y0, y1, z0, z1):
    return [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)]


def model():
    """(名前, 種類, 面) のリスト．種類は prio の区分．順番が KK Board の板の順になる．"""
    S = (0, -1, 0)
    items = []
    # 屋根（切妻）．斜めの重なりを作らないように描く（直角でない重なりは小さな残りが出るため）
    #   ・下の面が妻壁の上端（z = H + 勾配 × 外壁からの距離）を通るよう，中心の面を c だけ上げる
    #   ・2 枚は棟で辺を共有させず，下の面の角が棟の上で接するところで止める
    cos = 1.0 / math.sqrt(1 + PITCH ** 2)
    sin = PITCH * cos
    c = TREAL / 2 / cos
    dy = TREAL / 2 * sin
    zc = lambda yy: H + PITCH * yy + c          # 南の屋根の中心の面（yy：外壁からの水平距離）
    ye = D / 2 - dy
    items.append(("屋根 南", "roof", _plate([(-OH, -OH, zc(-OH)), (W + OH, -OH, zc(-OH)), (W + OH, ye, zc(ye)),
                                             (-OH, ye, zc(ye))], out=(0, -PITCH, 1))))
    items.append(("屋根 北", "roof", _plate([(-OH, D + OH, zc(-OH)), (-OH, D - ye, zc(ye)), (W + OH, D - ye, zc(ye)),
                                             (W + OH, D + OH, zc(-OH))], out=(0, PITCH, 1))))
    # 妻壁（東西）と北の壁．窓は穴
    gable = lambda x: [(x, 0, 0), (x, D, 0), (x, D, H), (x, D / 2, RIDGE), (x, 0, H)]
    items.append(("西の壁", "wall", _plate(gable(0.0), [_yz(0.0, 1820, 3640, 900, 2000), _yz(0.0, 2275, 3185, 3800, 4700)],
                                           out=(-1, 0, 0))))
    items.append(("東の壁", "wall", _plate(gable(W), [_yz(W, 910, 1820, 900, 2000), _yz(W, 2275, 3185, 3800, 4700)],
                                           out=(1, 0, 0))))
    items.append(("北の壁", "wall", _plate(_xz(D, 0, W, 0, HT),
                                           [_xz(D, 910, 2730, 900, 2000), _xz(D, 4550, 6370, 900, 2000),
                                            _xz(D, 1365, 2275, 3800, 4700), _xz(D, 4550, 5915, 3800, 4700)],
                                           out=(0, 1, 0))))
    # 南の軸組（y = 0 の面の中．部材どうしは重ならず，辺で接する）
    items.append(("土台", "frame", _plate(_xz(0, 0, W, 0, 105), out=S)))
    items.append(("通し柱 西", "frame", _plate(_xz(0, 0, 120, 105, H - 240), out=S)))
    items.append(("通し柱 東", "frame", _plate(_xz(0, W - 120, W, 105, H - 240), out=S)))
    items.append(("胴差し", "frame", _plate(_xz(0, 120, W - 120, H1 - DOSA, H1), out=S)))
    items.append(("軒桁", "frame", _plate(_xz(0, 0, W, H - 240, HT), out=S)))
    for k, xc in enumerate((1820.0, 3640.0, 5460.0)):
        items.append(("管柱 1 階 {}".format(k + 1), "frame", _plate(_xz(0, xc - 52.5, xc + 52.5, 105, H1 - DOSA), out=S)))
    for k, xc in enumerate((1820.0, 3640.0, 5460.0)):
        items.append(("管柱 2 階 {}".format(k + 1), "frame", _plate(_xz(0, xc - 52.5, xc + 52.5, H1, H - 240), out=S)))
    # 筋かい（幅 90）：2 階の両端の柱間に，胴差しから軒桁まで．上下の端は水平に切る
    # （床と斜めに交わらないよう 2 階に置く）
    z0, z1 = H1, H - 240
    for a, b, rise in ((120.0, 1820.0 - 52.5, True), (5460.0 + 52.5, W - 120, False)):
        th = math.atan2(z1 - z0, b - a)
        w = 90.0 / math.sin(th)
        if rise:        # 左下から右上へ
            pts = [(a, 0, z0), (a + w, 0, z0), (b, 0, z1), (b - w, 0, z1)]
        else:           # 右下から左上へ
            pts = [(b - w, 0, z0), (b, 0, z0), (a + w, 0, z1), (a, 0, z1)]
        items.append(("筋かい {}".format("西" if rise else "東"), "frame", _plate(pts, out=S)))
    # 床：板厚を変えても，相手の板が床の板厚の全体を受けるように置く（欠き取りが貫通してきれいに切れる）
    #   2 階：胴差し（せい 360）の高さの中央．1/50 で板厚 7 mm（実寸 350）まで胴差しに収まる
    #   1 階：土台より上の床の高さ（405）．南面では柱だけと交わる
    z2 = H1 - DOSA / 2
    items.append(("2 階の床", "floor", _plate([(0, 0, z2), (W, 0, z2), (W, D, z2), (0, D, z2)], out=(0, 0, 1))))
    items.append(("1 階の床", "floor", _plate([(0, 0, FL1), (W, 0, FL1), (W, D, FL1), (0, D, FL1)], out=(0, 0, 1))))
    return items


def score_lines():
    """北の壁の目地（455 ごと）．板厚を変えても板の上にあるよう，壁の中心の面に描く．"""
    y = D
    return [rg.LineCurve(rg.Point3d(0, y, z), rg.Point3d(W, y, z)) for z in [455.0 * k for k in range(1, 13)]]


def run(root, log):
    import ghtest
    import samples as SM
    from rhino_gh import Canvas
    from Grasshopper.Kernel.Types import GH_Brep, GH_Curve
    from Grasshopper.Kernel.Special import GH_ButtonObject
    pf = ghtest.PluginFactory(log)
    if "KK Start" not in pf.proxies:
        log("plugin (with KK Start) not loaded")
        return False
    cv = Canvas(pf)
    # 定義を組んだ KK Start（ボタンがつながっているので，開いても勝手にアンケートは開かない）
    start = cv._place(pf.make("KK_Start"), 120, 60)
    from kamikiri import gh as G, wizard as W_      # 組み立ては src の版で行う（解くのはプラグインのコンポーネント）
    G.attach_left(cv.doc, start, "ask", GH_ButtonObject())
    x0, y0 = 360.0, 560.0
    built = W_.build(cv.doc, x0, y0, ANSWERS, make=lambda name: pf.make(name))
    items = model()
    for _, _, b in items:
        built["model"].PersistentData.Append(GH_Brep(b))
    for c in score_lines():
        built["score"].PersistentData.Append(GH_Curve(c))
    # 説明と prio
    desc = ["事例：2 階建ての軸組木造（切妻屋根）",
            "実寸（mm）で描いたモデルを 1/50，板厚 2 mm の模型にする．板厚 2 mm は実寸の 100 mm で，105 角の柱にほぼ合う．",
            "北・東・西の外壁，1・2 階の床，屋根は面で描いた．南面は壁を張らず，土台・柱・胴差し・軒桁・筋かいを",
            "壁の面の中に細い板として描いて，軸組を見せている（部材どうしは重ねずに辺で接するように描く）．",
            "板の勝ち負けは prio で決めた：屋根 3 ＞ 軸組 2.5 ＞ 壁 2 ＞ 床 1．床は壁と軸組の内側に納まる．",
            "床は，相手の板が床の板厚の全体を受けるように置いた：2 階の床は胴差し（せい 360）の高さの中央，1 階の床は",
            "土台より上（床高 405）．筋かいは床と斜めに交わらないよう 2 階に置いた．こうすると，KK Start で板厚を変えても納まる．",
            "北の壁の外側の面に，455 ごとの目地（切り込み線）を描いた．",
            "斜めの屋根は，直角でない重なりを作らないように描いた（Kamikiri は直角でない角に小さな残りが出る）：",
            "屋根の下の面が妻壁の上端を通る高さにし，2 枚の屋根は棟で下の角どうしが接するところで止める．",
            "北の壁と軒桁の上端は，屋根の下の面に外側の角で接する高さ（20 mm 下げる）にした．"]
    SM.panel(cv, "\n".join(desc), x0, y0 - 470, 1680, 250, color=(235, 245, 255))
    names = ["{} {}：{:g}".format(i + 1, n, PRIO[k]) for i, (n, k, _) in enumerate(items)]
    pp = SM.panel(cv, "\n".join("{:g}".format(PRIO[k]) for _, k, _ in items), x0 + 560, y0 + 330, 60, 300, split=True)
    pp.NickName = "prio"
    [p for p in built["joint"].Params.Input if p.Name == "prio"][0].AddSource(pp)
    pn = SM.panel(cv, "prio（入力の順）\n" + "\n".join(names), x0 + 360, y0 + 330, 190, 300)
    G.make_group(cv.doc, [pp, pn], "板の優先度（大きいほど勝つ）", (60, 200, 170, 120))
    cv.solve()

    r = dict(board=built["board"], joint=built["joint"], layout=built["layout"], geo=built["model"],
             v={"label": "1/50，板厚 2 mm，prio：屋根 ＞ 軸組 ＞ 壁 ＞ 床"})
    m = SM.metrics(cv, r)
    msgs = cv.messages()
    for x in msgs:
        log("  message:", x)
    log("board info:", m["binfo"])
    log("joint/layout info:", m["info"])
    log("parts:", m["parts"])
    bad = [x for x in msgs if "Error" in x or "重なりが残った" in x or "失敗" in x or "すべて欠き取られた" in x]
    checks = {"boards": m["nboards"] == len(items), "no bad message": not bad, "sheets": m["nsheets"] >= 1,
              "score": m["nsc"] > 0, "tabs 0": m["tabs"] == 0}
    log("wood checks:", checks, "boards", m["nboards"], "/", len(items), "sheets", m["nsheets"], "score", m["nsc"])
    img = os.path.join(root, "examples", "img", "wood2f.png")
    SM.shot(img, {"title": "事例：2 階建ての軸組木造（1/50）", "tags": True}, [r], [m], log)
    path = os.path.join(root, "examples", "01_wood2f.gh")
    log("saved:", path, cv.save(path))
    try:
        ghtest.canvas_shot(cv.doc, os.path.join(root, "build", "canvas_wood.png"), log)
    except Exception as ex:
        log("canvas shot error:", ex)
    # 利用者の操作の再現（保存の後）：ask でアンケートを開き，板厚を変える → 今ある定義が変わり，モデルはそのまま．
    # 市販のどの板厚でも警告が出ないこと
    ok_t = True
    for tt in ("1", "3", "5", "7"):
        W_._AUTO = {"answers": {"t": tt, "_target": "update"}}
        try:
            W_.open_dialog(cv.doc, start)
        finally:
            W_._AUTO = None
        got = W_._built[-1][0]
        cv.solve()
        m2 = SM.metrics(cv, r)
        msgs2 = cv.messages()
        for x in msgs2:
            log("  message (t = {}):".format(tt), x)
        nboard = len([o for o in cv.doc.Objects if getattr(o, "Name", "") == "KK Board"])
        re_ = {"read back scale 50": got.get("scale") == "50", "read back rule wall": got.get("rule") == "wall",
               "one board comp": nboard == 1, "model kept": built["model"].PersistentDataCount == len(items),
               "t": "板厚 {} mm".format(tt) in m2["binfo"], "boards": m2["nboards"] == len(items),
               "no warning": not [x for x in msgs2 if "Warning" in x or "Error" in x]}
        log("wood: t = {} by questionnaire:".format(tt), re_, "sheets", m2["nsheets"])
        ok_t &= all(re_.values())
    return all(checks.values()) and ok_t
