"""DXF（R12，AC1009）の書き出しと読み込み．Rhino に依存しない．

R12 はほとんどのレーザー加工機のソフトが読める．単位の情報は持たないので，mm として読ませる．
"""
from kamikiri.i18n import T

LAYERS = {"CUT": 1, "SCORE": 5, "SHEET": 8}    # レイヤ名と色番号（1 赤：切断，5 青：切り込み，8 灰：シートの外枠）


def _aci_table():
    """AutoCAD の色番号（ACI）1〜255 の RGB．"""
    t = {1: (255, 0, 0), 2: (255, 255, 0), 3: (0, 255, 0), 4: (0, 255, 255), 5: (0, 0, 255), 6: (255, 0, 255),
         7: (255, 255, 255), 8: (128, 128, 128), 9: (192, 192, 192)}
    levels = [255, 255, 204, 204, 153, 153, 127, 127, 76, 76]
    for i in range(10, 250):
        h = ((i - 10) // 10) * 15.0
        k = (i - 10) % 10
        v = levels[k] / 255.0
        s = 1.0 if k % 2 == 0 else 0.5
        c = v * s
        x = c * (1 - abs((h / 60.0) % 2 - 1))
        m = v - c
        r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
        t[i] = tuple(int((u + m) * 255 + 1e-6) for u in (r, g, b))      # AutoCAD の表は切り捨て（127.5 → 127）
    for i, gray in zip(range(250, 256), (51, 80, 105, 130, 190, 255)):
        t[i] = (gray, gray, gray)
    return t


ACI = _aci_table()


def nearest_aci(rgb):
    """RGB にいちばん近い色番号．黒と白は 7（背景に応じて黒か白で表示される色）にする．"""
    r, g, b = [int(v) for v in rgb[:3]]
    if (r, g, b) in ((0, 0, 0), (255, 255, 255)):
        return 7
    best = min((k for k in ACI if k != 7), key=lambda k: (ACI[k][0] - r) ** 2 + (ACI[k][1] - g) ** 2 + (ACI[k][2] - b) ** 2)
    return best


def _num(v):
    s = "{:.4f}".format(float(v)).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def write(path, entities, layers=None):
    """entities を DXF に書く．

    entities：次の dict のリスト（座標は mm）．"color" に色番号を入れると，図形にも色を書く（省略時はレイヤの色）
      {"type": "poly", "layer": "CUT", "pts": [(x, y), ...], "closed": True}
      {"type": "circle", "layer": "CUT", "c": (x, y), "r": 半径}
    layers：{レイヤ名: 色番号}．省略時は LAYERS
    """
    layers = dict(layers or LAYERS)
    for e in entities:
        layers.setdefault(e.get("layer", "CUT"), 7)
    xs, ys = [0.0], [0.0]
    for e in entities:
        if e["type"] == "poly":
            xs += [p[0] for p in e["pts"]]
            ys += [p[1] for p in e["pts"]]
        else:
            xs += [e["c"][0] - e["r"], e["c"][0] + e["r"]]
            ys += [e["c"][1] - e["r"], e["c"][1] + e["r"]]
    out = []

    def g(code, value):
        out.append(str(code))
        out.append(value if isinstance(value, str) else _num(value))

    g(0, "SECTION"); g(2, "HEADER")
    g(9, "$ACADVER"); g(1, "AC1009")
    g(9, "$EXTMIN"); g(10, min(xs)); g(20, min(ys)); g(30, 0)
    g(9, "$EXTMAX"); g(10, max(xs)); g(20, max(ys)); g(30, 0)
    g(0, "ENDSEC")
    g(0, "SECTION"); g(2, "TABLES")
    g(0, "TABLE"); g(2, "LTYPE"); g(70, "1")
    g(0, "LTYPE"); g(2, "CONTINUOUS"); g(70, "0"); g(3, "Solid line"); g(72, "65"); g(73, "0"); g(40, 0)
    g(0, "ENDTAB")
    g(0, "TABLE"); g(2, "LAYER"); g(70, str(len(layers)))
    for name, color in layers.items():
        g(0, "LAYER"); g(2, name); g(70, "0"); g(62, str(int(color))); g(6, "CONTINUOUS")
    g(0, "ENDTAB")
    g(0, "ENDSEC")
    g(0, "SECTION"); g(2, "ENTITIES")
    for e in entities:
        lay = e.get("layer", "CUT")
        col = e.get("color")
        if e["type"] == "poly":
            pts = list(e["pts"])
            if len(pts) < 2:
                continue
            g(0, "POLYLINE"); g(8, lay)
            if col:
                g(62, str(int(col)))
            g(66, "1"); g(10, 0); g(20, 0); g(30, 0)
            g(70, "1" if e.get("closed", True) else "0")
            for x, y in pts:
                g(0, "VERTEX"); g(8, lay); g(10, x); g(20, y); g(30, 0)
            g(0, "SEQEND"); g(8, lay)
        elif e["type"] == "circle":
            g(0, "CIRCLE"); g(8, lay)
            if col:
                g(62, str(int(col)))
            g(10, e["c"][0]); g(20, e["c"][1]); g(30, 0); g(40, e["r"])
        else:
            raise ValueError(T("未対応の図形：{}", "Unsupported entity: {}").format(e["type"]))
    g(0, "ENDSEC")
    g(0, "EOF")
    with open(path, "w", encoding="ascii", newline="\r\n") as f:
        f.write("\n".join(out) + "\n")
    return path


def read(path):
    """write で書いた DXF を読む（確認用）．戻り値は write の entities と同じ形のリストと，レイヤの dict．"""
    with open(path, encoding="ascii") as f:
        lines = [s.strip() for s in f.read().splitlines()]
    pairs = [(int(lines[i]), lines[i + 1]) for i in range(0, len(lines) - 1, 2)]
    ents, layers = [], {}
    cur, sec, i = None, None, 0
    while i < len(pairs):
        c, v = pairs[i]
        if c == 0 and v == "SECTION":
            sec = pairs[i + 1][1]
            i += 2
            continue
        if sec == "TABLES" and c == 0 and v == "LAYER":
            name, color, i = None, None, i + 1
            while i < len(pairs) and pairs[i][0] != 0:
                if pairs[i][0] == 2:
                    name = pairs[i][1]
                elif pairs[i][0] == 62:
                    color = int(pairs[i][1])
                i += 1
            layers[name] = color
            continue
        if sec == "ENTITIES" and c == 0:
            if v == "POLYLINE":
                cur = {"type": "poly", "layer": None, "pts": [], "closed": False}
                i += 1
                while pairs[i][0] != 0:
                    if pairs[i][0] == 8:
                        cur["layer"] = pairs[i][1]
                    elif pairs[i][0] == 62:
                        cur["color"] = int(pairs[i][1])
                    elif pairs[i][0] == 70:
                        cur["closed"] = bool(int(pairs[i][1]) & 1)
                    i += 1
                continue
            if v == "VERTEX":
                x = y = 0.0
                i += 1
                while pairs[i][0] != 0:
                    if pairs[i][0] == 10:
                        x = float(pairs[i][1])
                    elif pairs[i][0] == 20:
                        y = float(pairs[i][1])
                    i += 1
                cur["pts"].append((x, y))
                continue
            if v == "SEQEND":
                ents.append(cur)
                cur = None
            elif v == "CIRCLE":
                e = {"type": "circle", "layer": None, "c": [0.0, 0.0], "r": 0.0}
                i += 1
                while pairs[i][0] != 0:
                    k, s = pairs[i]
                    if k == 8:
                        e["layer"] = s
                    elif k == 62:
                        e["color"] = int(s)
                    elif k == 10:
                        e["c"][0] = float(s)
                    elif k == 20:
                        e["c"][1] = float(s)
                    elif k == 40:
                        e["r"] = float(s)
                    i += 1
                e["c"] = tuple(e["c"])
                ents.append(e)
                continue
        i += 1
    return ents, layers
