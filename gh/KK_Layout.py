"""KK Layout：板をシートに並べる（板厚ごとに別のシート）．
入力  B      (list)           板（KK Board または KK Joint）
      W, H   (float, item)    シートの幅と高さ [mm]（既定 594 × 420：A2）
      margin (float, item)    縁の余白 [mm]（既定 5）
      gap    (float, item)    部材どうしのすき間 [mm]（既定 3）
      rot    (bool,  item)    90° 回して置くことを許す（既定 True）
      origin (Point3d, item)  シートを並べ始める位置（省略時はモデルの右）
出力  L, C, Sc, F, tag, info
"""
# ==== kamikiri import ====
import os, sys
_src = os.environ.get("KAMIKIRI_SRC") or os.path.join(os.path.expanduser("~"), "projects", "gh-kamikiri", "src")
if _src not in sys.path:
    sys.path.insert(0, _src)
# ==== end import ====
import Rhino.Geometry as rg
from kamikiri import geom, gh, sheet
from kamikiri.i18n import T

L = C = Sc = F = tag = info = None
try:
    boards = [b for b in gh.flatten(B) if type(b).__name__ == "Board"]
    if not boards:
        gh.message(ghenv, T("B に板（KK Board か KK Joint の B）をつなぐ", "Connect boards (B of KK Board or KK Joint) to B"), "warning")
    else:
        W_ = 594.0 if W is None else W
        H_ = 420.0 if H is None else H
        o = gh.unwrap(origin)
        if o is None:
            bb = rg.BoundingBox.Empty
            for b in boards:
                if b.slab is not None:
                    bb.Union(b.slab.GetBoundingBox(True))
            o = rg.Point3d(bb.Max.X + 0.2 * max(W_, H_), bb.Min.Y, 0) if bb.IsValid else rg.Point3d(0, 0, 0)
        lay, big = sheet.make_layout(boards, W_, H_, 5.0 if margin is None else margin, 3.0 if gap is None else gap,
                                     True if rot is None else bool(rot), o)
        if big:
            gh.message(ghenv, T("シート（{:g} × {:g}）に入らない板：{}．シートを大きくするか，モデルを分ける", "Boards that do not fit on the sheet ({:g} x {:g}): {}. Use a larger sheet or split the model").format(
                W_, H_, T("，", ", ").join(big)), "error")
        L = lay
        C = gh.to_tree([[c for _, crvs in s.items for c in crvs] for s in lay.sheets])
        Sc = gh.to_tree([[c for scs in s.scores for c in scs] for s in lay.sheets])
        F = [s.frame() for s in lay.sheets]
        tag = []
        for s in lay.sheets:
            for name, crvs in s.items:
                mp = rg.AreaMassProperties.Compute(crvs[0])
                tag.append(rg.TextDot(name, mp.Centroid if mp else crvs[0].PointAtStart))
        info = [T("シート {} 枚（{:g} × {:g} mm）", "{} sheet(s) ({:g} x {:g} mm)").format(len(lay.sheets), W_, H_)]
        for s in lay.sheets:
            info.append(T("{}：板厚 {:g} mm，部材 {} 枚，使用率 {:.0%}", "{}: thickness {:g} mm, {} part(s), usage {:.0%}").format(
                s.index + 1, s.t, len(s.items), s.used_area() / (s.W * s.H)))
except Exception as e:
    gh.message(ghenv, str(e), "error")
