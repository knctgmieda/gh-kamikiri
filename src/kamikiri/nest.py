"""部材をシートに並べる．Rhino に依存しない．

部材は外接長方形で扱う（MaxRects 法，短辺の余りが最小の位置に置く）．
部材の向きは，外形を囲む面積最小の長方形が軸にそろうように回してから並べる．
"""
import math
from kamikiri.i18n import T

EPS = 1e-9


def convex_hull(pts):
    """2 次元の点の凸包（反時計回り）．"""
    p = sorted(set((float(x), float(y)) for x, y in pts))
    if len(p) <= 2:
        return p

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for q in p:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(p):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return lower[:-1] + upper[:-1]


def _rot_bbox(pts, a):
    c, s = math.cos(-a), math.sin(-a)
    xs = [x * c - y * s for x, y in pts]
    ys = [x * s + y * c for x, y in pts]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def min_rect(pts):
    """点を囲む面積最小の長方形．

    戻り値 (a, w, h, xmin, ymin)：点を角度 -a 回すと [xmin, xmin + w] × [ymin, ymin + h] に入る．w ≥ h．
    面積が同じなら回転の小さい向きを選ぶ（軸にそろった長方形はそのままの向きになる）．
    """
    hull = convex_hull(pts)
    if not hull:
        raise ValueError(T("点がない", "No points"))
    if len(hull) == 1:
        return 0.0, 0.0, 0.0, hull[0][0], hull[0][1]
    best = None
    for i in range(len(hull)):
        (x0, y0), (x1, y1) = hull[i], hull[(i + 1) % len(hull)]
        if abs(x1 - x0) + abs(y1 - y0) < EPS:
            continue
        a = math.atan2(y1 - y0, x1 - x0)
        a = (a + math.pi / 4) % (math.pi / 2) - math.pi / 4      # 90° ごとに同じ長方形：-45°〜45° にそろえる
        xm, ym, w, h = _rot_bbox(hull, a)
        key = (round(w * h, 9), abs(a))
        if best is None or key < best[0]:
            best = (key, a, w, h, xm, ym)
    _, a, w, h, xm, ym = best
    if h > w + EPS:                       # 横長にそろえる
        a += math.pi / 2
        xm, ym, w, h = _rot_bbox(hull, a)
    return a, w, h, xm, ym


class _Bin:
    """MaxRects 法の 1 枚のシート（余白とすき間を除いた領域）．"""

    def __init__(self, W, H):
        self.W, self.H = W, H
        self.free = [(0.0, 0.0, W, H)]
        self.used = []

    def find(self, w, h, rot):
        best = None
        cands = [(w, h, False), (h, w, True)] if rot and abs(w - h) > EPS else [(w, h, False)]
        for fx, fy, fw, fh in self.free:
            for rw, rh, r in cands:
                if rw <= fw + EPS and rh <= fh + EPS:
                    dw, dh = fw - rw, fh - rh
                    key = (round(min(dw, dh), 9), round(max(dw, dh), 9), round(fy, 9), round(fx, 9))
                    if best is None or key < best[0]:
                        best = (key, fx, fy, rw, rh, r)
        return best

    def place(self, x, y, w, h):
        new = []
        for fx, fy, fw, fh in self.free:
            if x >= fx + fw - EPS or x + w <= fx + EPS or y >= fy + fh - EPS or y + h <= fy + EPS:
                new.append((fx, fy, fw, fh))
                continue
            if x > fx + EPS:
                new.append((fx, fy, x - fx, fh))
            if x + w < fx + fw - EPS:
                new.append((x + w, fy, fx + fw - x - w, fh))
            if y > fy + EPS:
                new.append((fx, fy, fw, y - fy))
            if y + h < fy + fh - EPS:
                new.append((fx, y + h, fw, fy + fh - y - h))
        # ほかの空き領域に含まれるものを除く
        keep = []
        for i, a in enumerate(new):
            inside = False
            for j, b in enumerate(new):
                if i != j and a[0] >= b[0] - EPS and a[1] >= b[1] - EPS and \
                        a[0] + a[2] <= b[0] + b[2] + EPS and a[1] + a[3] <= b[1] + b[3] + EPS:
                    if a != b or i > j:
                        inside = True
                        break
            if not inside:
                keep.append(a)
        self.free = keep
        self.used.append((x, y, w, h))


def pack(items, W, H, margin=5.0, gap=3.0, rot=True):
    """外接長方形をシートに並べる．

    items：[(key, w, h)]．W, H：シートの寸法．margin：シートの縁の余白．gap：部材どうしのすき間．
    rot：90° 回して置くことを許す．
    戻り値 (sheets, too_big)
      sheets[k]：[(key, x, y, rotated)]．(x, y) は置いた外接長方形の左下（シートの左下が原点）．
                 rotated が True なら 90° 回して置いた（幅と高さが入れ替わる）
      too_big：どのシートにも入らない key のリスト
    """
    if W <= 0 or H <= 0:
        raise ValueError(T("シートの寸法は正の値にする", "Sheet size must be positive"))
    bw, bh = W - 2 * margin + gap, H - 2 * margin + gap
    if bw <= gap or bh <= gap:
        raise ValueError(T("余白がシートに対して大きすぎる", "The margin is too large for the sheet"))
    order = sorted(items, key=lambda it: (-max(it[1], it[2]), -it[1] * it[2]))
    bins, sheets, too_big = [], [], []
    for key, w, h in order:
        iw, ih = w + gap, h + gap
        done = False
        for b, sh in zip(bins, sheets):
            f = b.find(iw, ih, rot)
            if f:
                b.place(f[1], f[2], f[3], f[4])
                sh.append((key, f[1] + margin, f[2] + margin, f[5]))
                done = True
                break
        if done:
            continue
        b = _Bin(bw, bh)
        f = b.find(iw, ih, rot)
        if f is None:
            too_big.append(key)
            continue
        b.place(f[1], f[2], f[3], f[4])
        bins.append(b)
        sheets.append([(key, f[1] + margin, f[2] + margin, f[5])])
    return sheets, too_big
