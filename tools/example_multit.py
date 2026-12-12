"""事例：複数の厚さのスチレンボードを使う（Rhino の中で tools\\rhino_build.py の multit から呼ぶ）．

実寸（mm）で描いた平屋（9,100 × 6,370，高さ 2,800，陸屋根）を 1/100 の模型にする．
床と屋根 5 mm，外壁 3 mm，間仕切り 1 mm．KK Board の t に，G の入力と同じ順の数のリスト（パネル）をつなぐ．
板厚ごとに別のシートになり，DXF も板厚ごとに別のファイルになる．
出力：examples\\03_multi_t.gh，examples\\img\\multi_t.png
"""
import Rhino.Geometry as rg

TOL = 0.001
W, D, H = 9100.0, 6370.0, 2800.0
XP, YP = 3640.0, 3640.0         # 間仕切りの位置
ANSWERS = {"model": "surface", "side": "center", "scale": "100", "t": "3", "rule": "floor", "cross": "split",
           "tabs": "yes", "sheet": "A4", "score": "no"}


def _plate(outer, holes=(), out=None):
    import samples
    return samples.plate(outer, holes, out)


def _xz(y, x0, x1, z0, z1):
    return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]


def _yz(x, y0, y1, z0, z1):
    return [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)]


def model():
    """(名前, 板厚 [mm], 面) のリスト．この順が t のリストの順になる．"""
    win = lambda f, a, b: f(a, b, 900, 2000)
    return [
        ("床", 5.0, _plate([(0, 0, 0), (W, 0, 0), (W, D, 0), (0, D, 0)], out=(0, 0, 1))),
        ("屋根", 5.0, _plate([(0, 0, H), (W, 0, H), (W, D, H), (0, D, H)], out=(0, 0, 1))),
        ("南の壁", 3.0, _plate(_xz(0, 0, W, 0, H), [_xz(0, 910, 2730, 900, 2000), _xz(0, 4550, 7280, 900, 2000)],
                               out=(0, -1, 0))),
        ("北の壁", 3.0, _plate(_xz(D, 0, W, 0, H), [_xz(D, 1365, 2275, 900, 2000), _xz(D, 5460, 6370, 900, 2000)],
                               out=(0, 1, 0))),
        ("西の壁", 3.0, _plate(_yz(0, 0, D, 0, H), [_yz(0, 2275, 4095, 900, 2000)], out=(-1, 0, 0))),
        ("東の壁", 3.0, _plate(_yz(W, 0, D, 0, H), [_yz(W, 1820, 2730, 900, 2000)], out=(1, 0, 0))),
        # 間仕切り：扉（幅 800，高さ 2,000）は床に接する切り欠き
        ("間仕切り 1", 1.0, _plate([(XP, 0, 0), (XP, 1820, 0), (XP, 1820, 2000), (XP, 2620, 2000), (XP, 2620, 0),
                                   (XP, D, 0), (XP, D, H), (XP, 0, H)], out=(1, 0, 0))),
        ("間仕切り 2", 1.0, _plate([(XP, YP, 0), (5460, YP, 0), (5460, YP, 2000), (6260, YP, 2000), (6260, YP, 0),
                                   (W, YP, 0), (W, YP, H), (XP, YP, H)], out=(0, 1, 0))),
    ]


def run(root, log):
    import samples as SM
    import example_common as C
    pf, cv, st, built, G, W_ = C.start(log, ANSWERS)
    items = model()
    C.fill(built, [b for _, _, b in items])
    # t の Value List を外し，入力の順の板厚のリスト（パネル）をつなぐ
    board = built["board"]
    tp = [p for p in board.Params.Input if p.Name == "t"][0]
    for s in list(tp.Sources):
        obj = s.Attributes.GetTopLevel.DocObject
        tp.RemoveSource(s)
        cv.doc.RemoveObject(obj, False)
    x0, y0 = 360.0, 560.0
    r0 = board.Attributes.Bounds
    tl = SM.panel(cv, "\n".join("{:g}".format(t) for _, t, _ in items), r0.Left - 140, y0 + 230, 50, 150, split=True)
    tl.NickName = "t"
    tp.AddSource(tl)
    names = SM.panel(cv, "t（入力の順）\n" + "\n".join("{} {}：{:g} mm".format(i + 1, n, t) for i, (n, t, _) in enumerate(items)),
                     r0.Left - 360, y0 + 230, 210, 150)
    G.make_group(cv.doc, [tl, names], "板厚のリスト（G の入力と同じ順）", (60, 200, 170, 120))
    built["summary"].UserText = str(built["summary"].UserText) + \
        "\n※ 板厚は，組み上がった後に t の Value List を外し，入力の順の板厚のリスト（下のパネル）に置き換えた"
    desc = ["事例：複数の厚さのスチレンボードを使う（1/100 の平屋）",
            "床と屋根は 5 mm，外壁は 3 mm，間仕切りは 1 mm．KK Board の t に，G の入力と同じ順の数のリスト（パネル．1 行に 1 つ）をつなぐ．",
            "数が足りないときは最後の値を使う．同じ板厚が続くときも，入力の数だけ書く．",
            "板厚は，突き付けで欠き取る長さ，角をふさぐために広げる量，ほぞの幅とほぞ穴にそれぞれの値で効く．",
            "KK Layout は板厚ごとに別のシートに並べ，KK Export は板厚ごとに別の DXF を書く（ファイル名に板厚が入る：kamikiri_01_t1mm.dxf など）．",
            "t をパネルで与えているので，KK Start で板厚を答えても t は変わらない（ほかの答えは反映される）．"]
    SM.panel(cv, "\n".join(desc), x0, y0 - 470, 1680, 250, color=(235, 245, 255))
    r = C.row(built, "床・屋根 5 mm，外壁 3 mm，間仕切り 1 mm（1/100）")
    m, msgs = C.finish(root, cv, r, "事例：複数の厚さのスチレンボード", "multi_t.png", "03_multi_t.gh", log)
    einfo = [str(G.unwrap(g)) for g in cv.out(built["export"], "info")]
    ts = sorted(set(round(b.t, 3) for b in G.flatten(cv.out(built["joint"], "J"))))
    checks = {"boards": m["nboards"] == len(items), "thicknesses": ts == [1.0, 3.0, 5.0],
              "sheets per thickness": m["nsheets"] == 3, "3 DXF": any("3 個の DXF" in x for x in einfo),
              "tabs": m["tabs"] > 0, "no warning": not C.bad_messages(msgs)}
    log("multi_t checks:", checks, "t", ts, "sheets", m["nsheets"], "export", einfo, "parts", m["parts"])
    return all(checks.values())
