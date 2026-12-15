"""Rhino に依存しない部分（配置，DXF）の確認．Rhino 付属の Python 3.9 で実行する．

    & "$env:USERPROFILE\.rhinocode\py39-rh8\python.exe" tests\test_core.py
"""
import math
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from kamikiri import dxf, nest  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print("{:4s} {} {}".format("OK" if ok else "NG", name, detail))
    if not ok:
        fails.append(name)


# ---- 面積最小の長方形：回した長方形から元の寸法と角度が戻る
for ang in (0.0, 0.3, -0.7, 1.2, math.pi / 2):
    w0, h0 = 80.0, 30.0
    c, s = math.cos(ang), math.sin(ang)
    pts = [(x * c - y * s + 5, x * s + y * c - 3) for x, y in [(0, 0), (w0, 0), (w0, h0), (0, h0), (w0 / 2, h0 / 3)]]
    a, w, h, xm, ym = nest.min_rect(pts)
    # 戻した点が [xm, xm+w] x [ym, ym+h] に入る
    cc, ss = math.cos(-a), math.sin(-a)
    rp = [(x * cc - y * ss, x * ss + y * cc) for x, y in pts]
    inside = all(xm - 1e-9 <= x <= xm + w + 1e-9 and ym - 1e-9 <= y <= ym + h + 1e-9 for x, y in rp)
    check("min_rect angle {:.2f}".format(ang), abs(w - w0) < 1e-9 and abs(h - h0) < 1e-9 and inside,
          "w={:.6f} h={:.6f} a={:.4f}".format(w, h, a))

# 軸にそろった長方形は回さない（横長なら 0°）
a, w, h, _, _ = nest.min_rect([(0, 0), (50, 0), (50, 20), (0, 20)])
check("min_rect axis aligned keeps angle 0", abs(a) < 1e-12 and (w, h) == (50, 20), "a={}".format(a))

# ---- 配置：重ならない，シートからはみ出さない，入らないものは too_big
random.seed(1)
items = [(i, random.uniform(10, 200), random.uniform(5, 120)) for i in range(60)] + [("big", 700, 50)]
W, H, m, gap = 594.0, 420.0, 5.0, 3.0
sheets, too_big = nest.pack(items, W, H, m, gap, rot=True)
size = {k: (w, h) for k, w, h in items}
ok_in, ok_ov, n = True, True, 0
for sh in sheets:
    rects = []
    for key, x, y, r in sh:
        w, h = size[key]
        if r:
            w, h = h, w
        rects.append((x, y, w, h))
        if x < m - 1e-9 or y < m - 1e-9 or x + w > W - m + 1e-9 or y + h > H - m + 1e-9:
            ok_in = False
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            a, b = rects[i], rects[j]
            # すき間 gap を保つ
            if a[0] < b[0] + b[2] + gap - 1e-9 and b[0] < a[0] + a[2] + gap - 1e-9 and \
                    a[1] < b[1] + b[3] + gap - 1e-9 and b[1] < a[1] + a[3] + gap - 1e-9:
                ok_ov = False
    n += len(sh)
check("pack inside sheet", ok_in)
check("pack no overlap (gap kept)", ok_ov)
check("pack all placed except too big", n == 60 and too_big == ["big"], "sheets={} placed={} too_big={}".format(
    len(sheets), n, too_big))
area = sum(w * h for k, w, h in items if k != "big")
check("pack usage reasonable", area / (len(sheets) * W * H) > 0.6,
      "usage {:.1%} on {} sheets".format(area / (len(sheets) * W * H), len(sheets)))

# ---- DXF：書いて読み戻す
ents = [{"type": "poly", "layer": "CUT", "pts": [(0, 0), (10.5, 0), (10.5, 20.25), (0, 20.25)], "closed": True},
        {"type": "circle", "layer": "CUT", "c": (5, 5), "r": 1.5},
        {"type": "poly", "layer": "SHEET", "pts": [(0, 0), (594, 0), (594, 420), (0, 420)], "closed": True}]
path = os.path.join(tempfile.mkdtemp(), "t.dxf")
dxf.write(path, ents)
back, layers = dxf.read(path)
check("dxf roundtrip", back[0]["pts"] == ents[0]["pts"] and back[0]["closed"] and back[1]["r"] == 1.5
      and back[1]["c"] == (5.0, 5.0) and back[2]["layer"] == "SHEET" and layers == {"CUT": 1, "SCORE": 5, "SHEET": 8},
      "{} entities, layers {}".format(len(back), layers))
txt = open(path, encoding="ascii").read()
check("dxf R12 header", "AC1009" in txt and txt.rstrip().endswith("EOF"))

# ---- 色番号：純色は正確に，ほかは近い色に
cases = {(255, 0, 0): 1, (255, 255, 0): 2, (0, 255, 0): 3, (0, 255, 255): 4, (0, 0, 255): 5, (255, 0, 255): 6,
         (0, 0, 0): 7, (255, 255, 255): 7, (128, 128, 128): 8, (255, 127, 127): 11, (204, 0, 0): 12}
got = {c: dxf.nearest_aci(c) for c in cases}
check("nearest_aci", got == cases, str({c: v for c, v in got.items() if v != cases[c]}))
check("aci table hues", dxf.ACI[30] == (255, 127, 0) and dxf.ACI[130] == (0, 255, 255) and dxf.ACI[170] == (0, 0, 255),
      "30={} 130={} 170={}".format(dxf.ACI[30], dxf.ACI[130], dxf.ACI[170]))
path2 = os.path.join(tempfile.mkdtemp(), "c.dxf")
dxf.write(path2, [{"type": "poly", "layer": "SCORE", "pts": [(0, 0), (5, 0)], "closed": False, "color": 5},
                  {"type": "circle", "layer": "CUT", "c": (1, 1), "r": 1, "color": 1}], {"CUT": 1, "SCORE": 5})
back2, lay2 = dxf.read(path2)
check("dxf entity colors", back2[0]["color"] == 5 and back2[1]["color"] == 1 and not back2[0]["closed"]
      and lay2 == {"CUT": 1, "SCORE": 5})

# ---- KK Start のアンケート：答え → 入力の値（Rhino なし）
from kamikiri import wizard  # noqa: E402

s = wizard.settings({})
check("wizard defaults", s["board"] == {"t": 2.0, "scale": 100.0, "mode": "surface", "side": "center"}
      and s["joint"] == {"rule": "floor", "cross": "split", "tabs": False}
      and s["layout"] == {"W": 594.0, "H": 420.0} and not s["score"] and "export" not in s, str(s))
check("wizard does not ask colors", "color" not in [q["key"] for q in wizard.QUESTIONS])
s = wizard.settings({"model": "surface", "side": "outer"})
check("wizard side outer -> back", s["board"]["side"] == "back")
s = wizard.settings({"model": "surface", "side": "inner"})
check("wizard side inner -> front", s["board"]["side"] == "front")
s = wizard.settings({"model": "volume", "side": "outer", "scale": "1", "t": "5", "tabs": "yes", "sheet": "A4"})
check("wizard volume: no side", "side" not in s["board"] and s["board"]["mode"] == "volume"
      and s["board"]["scale"] == 1.0 and s["board"]["t"] == 5.0 and s["joint"]["tabs"]
      and (s["layout"]["W"], s["layout"]["H"]) == (297.0, 210.0), str(s))
check("wizard auto asks side", "side" in wizard.settings({"model": "auto"})["board"])
lines = wizard.summary({"model": "solid"})
check("wizard summary skips side", not any("面は壁のどこ" in x for x in lines) and len(lines) == len(wizard.QUESTIONS),
      str(len(lines)))
s = wizard.settings({"scale": "custom", "scale_value": "150"})
check("wizard custom scale 150", s["board"]["scale"] == 150.0, str(s["board"]))
check("wizard custom scale in summary", any("1/150" in x for x in wizard.summary({"scale": "custom", "scale_value": "150"})))
for bad in ("0", "-5", "abc", ""):
    try:
        wizard.settings({"scale": "custom", "scale_value": bad})
        ok = False
    except ValueError:
        ok = True
    check("wizard custom scale rejects {!r}".format(bad), ok)
check("wizard fixed scale ignores the box", wizard.settings({"scale": "200", "scale_value": "abc"})["board"]["scale"] == 200.0)
check("wizard options unique", all(len(set(v for v, _ in q["options"])) == len(q["options"]) for q in wizard.QUESTIONS))

# ---- プラグインに埋め込むモジュール：src\kamikiri のすべてが，使われる前の順で入っている
# （入っていないと，この PC では手元の src を読んで動くが，ほかの PC では import に失敗する）
import re  # noqa: E402
_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
_mods = eval(re.search(r"^MODULES = (\[.*?\])", open(os.path.join(_root, "tools", "rhino_gh.py"), encoding="utf-8").read(),
                       re.M).group(1))
_files = sorted(f[:-3] for f in os.listdir(os.path.join(_root, "src", "kamikiri")) if f.endswith(".py"))
check("embedded modules cover src", sorted(_mods) == _files, "MODULES {} files {}".format(_mods, _files))
_order_ok = True
for _k, _m in enumerate(_mods):
    _txt = open(os.path.join(_root, "src", "kamikiri", _m + ".py"), encoding="utf-8").read()
    for _dep in re.findall(r"^from kamikiri\.(\w+) import", _txt, re.M):     # 読み込むときに使うモジュール
        if _dep not in _mods[:_k]:
            _order_ok = False
            print("   ", _m, "needs", _dep, "before it")
check("embedded modules order", _order_ok)

# ---- 英語の画面：wizard の文に日本語が残っていない
import subprocess  # noqa: E402
_code = ("import os,sys,re;os.environ['KAMIKIRI_LANG']='en';sys.path.insert(0,{!r});from kamikiri import wizard as w;"
         "t=w.summary(dict(w.defaults(),score='yes'))+[q['q'] for q in w.QUESTIONS]+[x for q in w.QUESTIONS for _,x in q['options']]"
         "+[q.get('hint','') for q in w.QUESTIONS];"
         "print(sum(1 for s in t if re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]',s)))").format(os.path.join(_root, "src"))
_out = subprocess.run([sys.executable, "-I", "-c", _code], capture_output=True, text=True)
check("english wizard has no japanese", _out.stdout.strip() == "0", _out.stdout + _out.stderr)

print("RESULT", "OK" if not fails else "NG " + ", ".join(fails))
sys.exit(1 if fails else 0)
