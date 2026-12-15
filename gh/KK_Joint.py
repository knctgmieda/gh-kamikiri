"""KK Joint：板どうしの重なりを解く（突き付け，分割，相欠き，ほぞ）．
入力  B     (list)         板（KK Board）
      rule  (str,   item)  floor / wall / order / area
      prio  (float, list)  板ごとの優先度（大きいほど勝つ）
      cross (str,   item)  split / halve
      tabs  (bool,  item)  ほぞを付ける
      tw    (float, item)  ほぞの幅 [mm]（省略時は接する板の厚い方の 2.5 倍，最小 3）
      tn    (int,   item)  1 か所のほぞの数（0 で自動）
      clr   (float, item)  すき間 [mm]（既定 0.1）
出力  J, S, Sc, tag, info
"""
# ==== kamikiri import ====
import os, sys
_src = os.environ.get("KAMIKIRI_SRC") or os.path.join(os.path.expanduser("~"), "projects", "gh-kamikiri", "src")
if _src not in sys.path:
    sys.path.insert(0, _src)
# ==== end import ====
from kamikiri import geom, gh
from kamikiri.i18n import T

B_in = gh.flatten(B)
J = S = Sc = tag = info = None
try:
    boards = [b for b in B_in if isinstance(b, geom.Board) or type(b).__name__ == "Board"]
    if len(boards) < len(B_in):
        gh.message(ghenv, T("B には KK Board の出力 B をつなぐ（板でないものを除いた）", "Connect the output B of KK Board to B (items that are not boards were removed)"), "warning")
    if not boards:
        gh.message(ghenv, T("B に板（KK Board の B）をつなぐ", "Connect boards (B of KK Board) to B"), "warning")
    else:
        pr = [float(x) for x in prio] if prio else None
        res = geom.make_joints(boards, rule=rule or "floor", prio=pr, cross_mode=cross or "split",
                               tabs=bool(tabs), tw=tw, tn=int(tn or 0),
                               clr=0.1 if clr is None else clr, tol=gh.doc_tolerance())
        gh.messages(ghenv, res.messages)
        J = res.boards
        S = [b.slab for b in J]
        Sc = [c for b in J for c in b.score_preview()]
        tag = [b.tag() for b in J]
        info = res.info
except Exception as e:
    gh.message(ghenv, str(e), "error")
