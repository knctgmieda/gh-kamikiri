"""KK Board：3D モデルからスチレンボードの板を取り出す．
入力  G      (list)         3D モデル（面，ポリサーフェス，ソリッド，Box）
      t      (float, list)  板厚 [mm]（既定 2）．G の入力ごとに与えられる（足りない分は最後の値）．
                            ソリッドはそれ自身の厚さ
      scale  (float, item)  縮尺の分母（1/100 なら 100．既定 1）
      mode   (str,   item)  auto / surface / solid / volume
      side   (str,   item)  面の板厚の位置：center / front / back
      score  (Curve, list)  切り込み線にする曲線（3D の板の表面か中心面の上に描く）
出力  B, S, Sc, tag, info
"""
# ==== kamikiri import ====
import os, sys
_src = os.environ.get("KAMIKIRI_SRC") or os.path.join(os.path.expanduser("~"), "projects", "gh-kamikiri", "src")
if _src not in sys.path:
    sys.path.insert(0, _src)
# ==== end import ====
from kamikiri import geom, gh
from kamikiri.i18n import T

try:
    gh.choice_lists(ghenv, ["t"])
except Exception as _e:
    gh.message(ghenv, T("選択肢のリストを作れなかった：{}", "Could not create the choice lists: {}").format(_e), "remark")

B = S = Sc = tag = info = None
try:
    geos = gh.flatten(G)
    if not geos:
        gh.message(ghenv, T("G に 3D モデル（面，ポリサーフェス，ソリッド）をつなぐ", "Connect a 3D model (surfaces, polysurfaces, solids) to G"), "warning")
    else:
        w = gh.unit_warning()
        if w:
            gh.message(ghenv, w, "warning")
        ts = [float(gh.unwrap(x)) for x in (t or []) if gh.unwrap(x) is not None] or [2.0]
        res = geom.make_boards(geos, t=ts, scale=1.0 if scale is None else scale,
                               mode=mode or "auto", side=side or "center", tol=gh.doc_tolerance(),
                               scores=gh.flatten(score))
        gh.messages(ghenv, res.messages)
        B = res.boards
        S = [b.slab for b in B]
        Sc = [c for b in B for c in b.score_preview()]
        tag = [b.tag() for b in B]
        info = res.info
except Exception as e:
    gh.message(ghenv, str(e), "error")
