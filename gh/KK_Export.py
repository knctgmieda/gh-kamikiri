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
from kamikiri.i18n import T

try:
    gh.choice_lists(ghenv, ["cutcol", "scorecol", "run"])
except Exception as _e:
    gh.message(ghenv, T("選択肢のリストを作れなかった：{}", "Could not create the choice lists: {}").format(_e), "remark")


def _rgb(c, default):
    c = gh.unwrap(c)
    if c is None:
        return default
    if hasattr(c, "R"):
        return (int(c.R), int(c.G), int(c.B))
    return tuple(int(v) for v in list(c)[:3])


def _name(aci):
    names = {1: T("赤", "red"), 2: T("黄", "yellow"), 3: T("緑", "green"), 4: T("水色", "cyan"), 5: T("青", "blue"), 6: T("マゼンタ", "magenta"), 7: T("黒（白）", "black (white)"), 8: T("灰", "grey")}
    return T("{}（色番号 {}）", "{} (colour number {})").format(names.get(aci, "RGB {}".format(dxf.ACI[aci])), aci)


files = info = None
try:
    lay = gh.unwrap(L)
    if lay is None or type(lay).__name__ != "Layout":
        gh.message(ghenv, T("L に KK Layout の L をつなぐ", "Connect L of KK Layout to L"), "warning")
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
            gh.message(ghenv, T("切断線と切り込み線が同じ色番号 {} になる．加工機で分けられないので，違う色にする", "Cut lines and score lines get the same colour number {}. The laser cutter cannot tell them apart, so use different colours").format(
                aci["CUT"]), "warning")
        nscore = sum(len(x) for s in lay.sheets for x in s.scores)
        colors = [T("切断線 CUT：{}", "Cut lines CUT: {}").format(_name(aci["CUT"])),
                  T("切り込み線 SCORE：{}，{} 本", "Score lines SCORE: {}, {} line(s)").format(_name(aci["SCORE"]), nscore)]
        if run:
            files, _ = sheet.export_dxf(lay, fd, nm, frame=bool(frame), cut_color=cc, score_color=sc)
            info = [T("{} 個の DXF を書き出した：{}", "Wrote {} DXF file(s): {}").format(len(files), fd)] + colors + \
                   [T("加工機のソフトでは単位を mm として読み込む", "Import them in the laser cutter software with units in mm")]
        else:
            info = [T("run を True にすると {} 個の DXF を {} に書き出す", "Set run to True to write {} DXF file(s) to {}").format(len(lay.sheets), fd)] + colors
except Exception as e:
    gh.message(ghenv, str(e), "error")
