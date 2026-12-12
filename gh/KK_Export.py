"""KK Export：シートごとに DXF を書き出す．
切断線はレイヤ CUT，切り込み線はレイヤ SCORE，シートの外枠はレイヤ SHEET．
入力  L        (item)          配置（KK Layout）
      folder   (str,    item)  保存先のフォルダ
      name     (str,    item)  ファイル名の頭（既定 kamikiri）
      cutcol   (Colour, item)  切断線の色（既定 赤）
      scorecol (Colour, item)  切り込み線の色（既定 青）
      frame    (bool,   item)  シートの外枠をレイヤ SHEET に入れる（既定 False）
      run      (bool,   item)  True で書き出す
出力  files, info
"""
# ==== kamikiri import ====
import os, sys
_src = os.environ.get("KAMIKIRI_SRC") or os.path.join(os.path.expanduser("~"), "projects", "gh-kamikiri", "src")
if _src not in sys.path:
    sys.path.insert(0, _src)
# ==== end import ====
import os
import Rhino
from kamikiri import dxf, gh, sheet

try:
    gh.choice_lists(ghenv, ["cutcol", "scorecol", "run"])
except Exception as _e:
    gh.message(ghenv, "選択肢のリストを作れなかった：{}".format(_e), "remark")


def _rgb(c, default):
    c = gh.unwrap(c)
    if c is None:
        return default
    if hasattr(c, "R"):
        return (int(c.R), int(c.G), int(c.B))
    return tuple(int(v) for v in list(c)[:3])


def _name(aci):
    names = {1: "赤", 2: "黄", 3: "緑", 4: "水色", 5: "青", 6: "マゼンタ", 7: "黒（白）", 8: "灰"}
    return "{}（色番号 {}）".format(names.get(aci, "RGB {}".format(dxf.ACI[aci])), aci)


files = info = None
try:
    lay = gh.unwrap(L)
    if lay is None or type(lay).__name__ != "Layout":
        gh.message(ghenv, "L に KK Layout の L をつなぐ", "warning")
    else:
        fd = folder
        if not fd:
            doc = Rhino.RhinoDoc.ActiveDoc
            path = doc.Path if doc is not None else None
            fd = os.path.dirname(path) if path else os.path.join(os.path.expanduser("~"), "Desktop")
        nm = name or "kamikiri"
        cc, sc = _rgb(cutcol, (255, 0, 0)), _rgb(scorecol, (0, 0, 255))
        aci = {"CUT": dxf.nearest_aci(cc), "SCORE": dxf.nearest_aci(sc)}
        if aci["CUT"] == aci["SCORE"]:
            gh.message(ghenv, "切断線と切り込み線が同じ色番号 {} になる．加工機で分けられないので，違う色にする".format(
                aci["CUT"]), "warning")
        nscore = sum(len(x) for s in lay.sheets for x in s.scores)
        colors = ["切断線 CUT：{}".format(_name(aci["CUT"])),
                  "切り込み線 SCORE：{}，{} 本".format(_name(aci["SCORE"]), nscore)]
        if run:
            files, _ = sheet.export_dxf(lay, fd, nm, frame=bool(frame), cut_color=cc, score_color=sc)
            info = ["{} 個の DXF を書き出した：{}".format(len(files), fd)] + colors + \
                   ["加工機のソフトでは単位を mm として読み込む"]
        else:
            info = ["run を True にすると {} 個の DXF を {} に書き出す".format(len(lay.sheets), fd)] + colors
except Exception as e:
    gh.message(ghenv, str(e), "error")
