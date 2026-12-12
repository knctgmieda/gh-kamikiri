"""KK Start：アンケートに答えると，Kamikiri の定義（板にする → 納まり → シートに並べる → DXF）を組み立てる．
置くとアンケートが開く．ask のボタンで開き直す．
入力  ask   (bool, item)  True（ボタン）でアンケートを開く
出力  info
"""
# ==== kamikiri import ====
import os, sys
_src = os.environ.get("KAMIKIRI_SRC") or os.path.join(os.path.expanduser("~"), "projects", "gh-kamikiri", "src")
if _src not in sys.path:
    sys.path.insert(0, _src)
# ==== end import ====
from kamikiri import gh, wizard

info = None
try:
    info = wizard.on_solve(ghenv, bool(ask))
except Exception as e:
    gh.message(ghenv, str(e), "error")
