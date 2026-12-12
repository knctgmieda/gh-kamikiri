"""コンポーネントのアイコン．図形の並びで定義し，SVG（プラグイン用）と画像（.gh 用）の両方に描く．

座標は 24×24．色は (r, g, b)．図形は次のタプル
  ("rrect", x0, y0, x1, y1, r, fill, stroke, width)
  ("poly",  [(x, y), ...], fill, stroke, width)
  ("line",  x0, y0, x1, y1, stroke, width, dash)        dash は None か (線, すき間)
"""


def shade(c, k):
    """k < 1 で暗く，k > 1 で白へ寄せる．"""
    if k <= 1:
        return tuple(int(v * k) for v in c)
    t = min(1.0, k - 1)
    return tuple(int(v + (255 - v) * t) for v in c)


WHITE = (255, 255, 255)


def shapes(file, color):
    color = tuple(color)
    dark = shade(color, 0.45)
    pale = shade(color, 1.65)
    mid = shade(color, 1.35)
    W = 0.9
    ops = [("rrect", 0.75, 0.75, 23.25, 23.25, 4.5, color, dark, 0.8)]

    def poly(pts, fill):
        ops.append(("poly", pts, fill, dark, W))

    if file == "KK_Start":          # アンケート：用紙に，チェックの付いた四角と線が 3 行
        poly([(5, 2.5), (19, 2.5), (19, 21.5), (5, 21.5)], WHITE)
        for k, y in enumerate((5.5, 10.5, 15.5)):
            poly([(7, y), (10, y), (10, y + 3), (7, y + 3)], pale if k else color)
            ops.append(("line", 11.5, y + 1.5, 17, y + 1.5, dark, 1.2, None))
        ops.append(("line", 7.6, 7.0, 8.4, 7.9, WHITE, 1.0, None))
        ops.append(("line", 8.4, 7.9, 9.6, 6.0, WHITE, 1.0, None))
    elif file == "KK_Board":        # 板 2 枚（等角図）
        for y in (10.0, 3.5):
            poly([(3.5, y + 4.5), (12, y + 0.5), (20.5, y + 4.5), (12, y + 8.5)], WHITE)
            poly([(3.5, y + 4.5), (12, y + 8.5), (12, y + 10.5), (3.5, y + 6.5)], pale)
            poly([(12, y + 8.5), (20.5, y + 4.5), (20.5, y + 6.5), (12, y + 10.5)], mid)
    elif file == "KK_Joint":        # ほぞ：2 枚の板が櫛の歯のように組み合う
        a, b, gap = 8.5, 15.0, 1.0
        rows = [3.5, 7.75, 12.0, 16.25, 20.5]
        left, right = [(3.5, 3.5)], [(20.5, 3.5)]
        for k in range(4):
            y0, y1 = rows[k], rows[k + 1]
            x = b if k % 2 == 0 else a
            left += [(x, y0), (x, y1)]
            right += [(x + gap, y0), (x + gap, y1)]
        poly(left + [(3.5, 20.5)], WHITE)
        poly(right + [(20.5, 20.5)], pale)
    elif file == "KK_Layout":       # シートに並べた部材（窓のある部材を含む）
        poly([(3, 4), (21, 4), (21, 20), (3, 20)], WHITE)
        g = shade(color, 1.15)
        poly([(5, 6), (12.5, 6), (12.5, 11), (5, 11)], g)
        poly([(14.5, 6), (19, 6), (19, 14), (14.5, 14)], g)
        poly([(5, 13), (12.5, 13), (12.5, 18), (5, 18)], g)
        poly([(7, 14.75), (10.5, 14.75), (10.5, 16.25), (7, 16.25)], WHITE)
        poly([(14.5, 16), (19, 16), (19, 18), (14.5, 18)], g)
    else:                           # DXF：書類と，赤い破線の切断線（部材の外形）
        poly([(5, 2.5), (14.5, 2.5), (19, 7), (19, 21.5), (5, 21.5)], WHITE)
        poly([(14.5, 2.5), (19, 7), (14.5, 7)], pale)
        cut = [(7.5, 9.5), (16.5, 9.5), (16.5, 19), (13.5, 19), (13.5, 16), (10.5, 16), (10.5, 19), (7.5, 19)]
        for i in range(len(cut)):
            (x0, y0), (x1, y1) = cut[i], cut[(i + 1) % len(cut)]
            ops.append(("line", x0, y0, x1, y1, color, 1.3, (1.6, 1.1)))
    return ops


# ---------------------------------------------------------------- SVG
def _hex(c):
    return "#{:02x}{:02x}{:02x}".format(*c)


def to_svg(ops, size=24):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{0}" viewBox="0 0 24 24">'.format(size)]
    for op in ops:
        if op[0] == "rrect":
            _, x0, y0, x1, y1, r, fill, stroke, w = op
            out.append('<rect x="{}" y="{}" width="{}" height="{}" rx="{}" fill="{}" stroke="{}" stroke-width="{}"/>'
                       .format(x0, y0, x1 - x0, y1 - y0, r, _hex(fill), _hex(stroke), w))
        elif op[0] == "poly":
            _, pts, fill, stroke, w = op
            out.append('<polygon points="{}" fill="{}" stroke="{}" stroke-width="{}" stroke-linejoin="round"/>'.format(
                " ".join("{:g},{:g}".format(x, y) for x, y in pts), _hex(fill), _hex(stroke), w))
        elif op[0] == "line":
            _, x0, y0, x1, y1, stroke, w, dash = op
            d = ' stroke-dasharray="{:g} {:g}"'.format(*dash) if dash else ""
            out.append('<line x1="{:g}" y1="{:g}" x2="{:g}" y2="{:g}" stroke="{}" stroke-width="{}"{}/>'.format(
                x0, y0, x1, y1, _hex(stroke), w, d))
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------- 画像（System.Drawing）
def to_bitmap(ops, size=24, supersample=4):
    import System
    import System.Drawing as sd
    S = supersample * size / 24.0
    big = sd.Bitmap(int(24 * S), int(24 * S))
    g = sd.Graphics.FromImage(big)
    g.SmoothingMode = sd.Drawing2D.SmoothingMode.AntiAlias
    g.Clear(sd.Color.Transparent)
    g.ScaleTransform(S, S)

    def col(c):
        return sd.Color.FromArgb(255, c[0], c[1], c[2])

    def arr(pts):
        a = System.Array.CreateInstance(sd.PointF, len(pts))
        for i, (x, y) in enumerate(pts):
            a[i] = sd.PointF(float(x), float(y))
        return a

    for op in ops:
        if op[0] == "rrect":
            _, x0, y0, x1, y1, r, fill, stroke, w = op
            path = sd.Drawing2D.GraphicsPath()
            path.AddArc(x0, y0, 2 * r, 2 * r, 180, 90)
            path.AddArc(x1 - 2 * r, y0, 2 * r, 2 * r, 270, 90)
            path.AddArc(x1 - 2 * r, y1 - 2 * r, 2 * r, 2 * r, 0, 90)
            path.AddArc(x0, y1 - 2 * r, 2 * r, 2 * r, 90, 90)
            path.CloseFigure()
            g.FillPath(sd.SolidBrush(col(fill)), path)
            g.DrawPath(sd.Pen(col(stroke), w), path)
        elif op[0] == "poly":
            _, pts, fill, stroke, w = op
            g.FillPolygon(sd.SolidBrush(col(fill)), arr(pts))
            pen = sd.Pen(col(stroke), w)
            pen.LineJoin = sd.Drawing2D.LineJoin.Round
            g.DrawPolygon(pen, arr(pts))
        elif op[0] == "line":
            _, x0, y0, x1, y1, stroke, w, dash = op
            pen = sd.Pen(col(stroke), w)
            if dash:
                d = System.Array.CreateInstance(System.Single, 2)
                d[0], d[1] = dash[0] / w, dash[1] / w
                pen.DashPattern = d
            g.DrawLine(pen, x0, y0, x1, y1)
    g.Dispose()
    bmp = sd.Bitmap(size, size)
    g2 = sd.Graphics.FromImage(bmp)
    g2.InterpolationMode = sd.Drawing2D.InterpolationMode.HighQualityBicubic
    g2.PixelOffsetMode = sd.Drawing2D.PixelOffsetMode.HighQuality
    g2.Clear(sd.Color.Transparent)
    g2.DrawImage(big, sd.Rectangle(0, 0, size, size))
    g2.Dispose()
    big.Dispose()
    return bmp
