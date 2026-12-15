"""Grasshopper との受け渡し．Rhino の中でだけ import する．"""
import Rhino
import Rhino.Geometry as rg
from kamikiri.i18n import T


def _from_guid(g):
    """形状の ID（Guid）から形状を取り出す．型を指定しない入力では，GH が形状を ID に置き換えて渡すことがある．"""
    try:
        import rhinoscriptsyntax as rs      # GH の中では GH の文書（ghdoc）の ID も引ける
        geo = rs.coercegeometry(g, False)
        if geo is not None:
            return geo
    except Exception:
        pass
    doc = Rhino.RhinoDoc.ActiveDoc
    obj = doc.Objects.FindId(g) if doc is not None else None
    if obj is not None:
        return obj.Geometry
    raise ValueError(T("形状の ID（{}）から形状を取り出せなかった", "Could not get geometry from the ID ({})").format(g))


def unwrap(g):
    """GH の包み（GH_Brep などの Goo）や形状の ID（Guid）から，中の値を取り出す．"""
    for _ in range(3):
        if g is None:
            return None
        name = type(g).__name__
        if name == "Guid":
            g = _from_guid(g)
        elif name.startswith("GH_") and hasattr(g, "Value"):
            g = g.Value
        elif hasattr(g, "ScriptVariable") and not isinstance(g, rg.GeometryBase):
            g = g.ScriptVariable()
        else:
            break
    return g


def flatten(items):
    out = []
    for x in items or []:
        x = unwrap(x)
        if isinstance(x, (list, tuple)):
            out.extend(flatten(x))
        elif x is not None:
            out.append(x)
    return out


def doc_tolerance(default=0.001):
    try:
        return Rhino.RhinoDoc.ActiveDoc.ModelAbsoluteTolerance
    except Exception:
        return default


def unit_warning():
    doc = Rhino.RhinoDoc.ActiveDoc
    if doc is not None and doc.ModelUnitSystem != Rhino.UnitSystem.Millimeters:
        return T("Rhino の単位が mm でない（現在：{}）．板厚やシートの寸法は mm のつもりで扱うので，単位を mm にするか，縮尺 scale で合わせる", "Rhino units are not mm (now: {}). Thicknesses and sheet sizes are taken as mm, so set the units to mm or adjust with scale").format(doc.ModelUnitSystem)
    return None


def to_tree(rows):
    """リストのリストを DataTree（枝 {i} に rows[i]）にする．"""
    import Grasshopper
    from Grasshopper.Kernel.Data import GH_Path
    t = Grasshopper.DataTree[object]()
    for i, r in enumerate(rows):
        p = GH_Path(i)
        t.EnsurePath(p)
        for v in r:
            t.Add(v, p)
    return t


CHOICES = {
    "t": {"items": [1.0, 2.0, 3.0, 5.0, 7.0], "default": 1, "label": "{:g} mm"},     # 市販の板厚
    "scale": {"pairs": [("1/50", 50.0), ("1/100", 100.0), ("1/200", 200.0), ("1/300", 300.0),
                        (T("模型の寸法（1/1）", "Model size (1/1)"), 1.0)], "default": 1, "custom": "1/{:g}"},   # custom：一覧にない縮尺の表示
    "mode": ["auto", "surface", "solid", "volume"],
    "side": ["center", "front", "back"],
    "rule": ["floor", "wall", "order", "area"],
    "cross": ["split", "halve"],
    "tabs": "toggle",
    "frame": "toggle",
    "run": "toggle",
    "cutcol": {"swatch": (255, 0, 0)},        # 色見本（Colour Swatch）
    "scorecol": {"swatch": (0, 0, 255)},
}
GROUP_COLOR = (60, 150, 170, 190)       # 自動でつないだ入力とコンポーネントをまとめるグループの色（ARGB）

_lists_done = set()
_pending = []           # 予約した作成処理（確認用に外から呼べるように残す）


def _layout(obj):
    """画面に出す前の定義では，位置と大きさがまだ計算されていないので計算させる．"""
    try:
        obj.Attributes.ExpireLayout()
        obj.Attributes.PerformLayout()
    except Exception:
        pass


def make_widget(name, value=None):
    """入力 name につなぐ部品（Value List，Boolean Toggle，色見本）を作る（定義にはまだ加えない）．
    value を与えればその値を選ぶ（なければ既定）．"""
    import System.Drawing as sd
    from Grasshopper.Kernel.Special import GH_ValueList, GH_ValueListItem, GH_BooleanToggle
    items = CHOICES[name]
    if items == "toggle":
        obj = GH_BooleanToggle()
        obj.CreateAttributes()
        obj.Value = bool(value)
    elif isinstance(items, dict) and "swatch" in items:     # 色見本
        from Grasshopper.Kernel.Special import GH_ColourSwatch
        obj = GH_ColourSwatch()
        obj.CreateAttributes()
        obj.SwatchColour = sd.Color.FromArgb(255, *(value or items["swatch"]))
    else:
        if isinstance(items, dict):             # 数の選択肢（表示, 値）
            pairs = items.get("pairs") or [(items["label"].format(v), v) for v in items["items"]]
            pairs = [(lab, "{!r}".format(float(v)), float(v)) for lab, v in pairs]
            idx = items.get("default", 0)
        else:                                   # 文字の選択肢
            pairs = [(str(it), '"{}"'.format(it), it) for it in items]
            idx = 0
        if value is not None:
            hit = [k for k, (_, _, v) in enumerate(pairs) if v == (float(value) if isinstance(items, dict) else value)]
            if not hit and isinstance(items, dict) and "custom" in items:     # 一覧にない数は項目を足して選ぶ
                v = float(value)
                pairs.append((items["custom"].format(v), "{!r}".format(v), v))
                hit = [len(pairs) - 1]
            if not hit:
                raise ValueError(T("{} の選択肢に {} がない", "{0} has no choice {1}").format(name, value))
            idx = hit[0]
        obj = GH_ValueList()
        obj.CreateAttributes()
        obj.ListItems.Clear()
        for lab, expr, _ in pairs:
            obj.ListItems.Add(GH_ValueListItem(lab, expr))
        obj.SelectItem(idx)
    obj.NickName = name
    return obj


def make_slider(name, lo, hi, value, decimals=0):
    import System
    from Grasshopper.Kernel.Special import GH_NumberSlider
    from Grasshopper.GUI.Base import GH_SliderAccuracy
    s = GH_NumberSlider()
    s.CreateAttributes()
    s.Slider.Minimum = System.Decimal(lo)
    s.Slider.Maximum = System.Decimal(hi)
    s.Slider.Type = GH_SliderAccuracy.Float if decimals else GH_SliderAccuracy.Integer
    s.Slider.DecimalPlaces = decimals
    s.SetSliderValue(System.Decimal(value))
    s.NickName = name
    return s


def attach_left(doc, comp, pname, obj):
    """obj をコンポーネントの入力 pname の左に置き（右端をコンポーネントの左 15 にそろえる），定義に加えてつなぐ．"""
    import System.Drawing as sd
    _layout(comp)
    p = [q for q in comp.Params.Input if q.Name == pname][0]
    if obj.Attributes is None:
        obj.CreateAttributes()
    left = comp.Attributes.Bounds.Left
    obj.Attributes.Pivot = sd.PointF(left - 170, p.Attributes.Bounds.Top)
    _layout(obj)
    dx = (left - 15) - obj.Attributes.Bounds.Right
    obj.Attributes.Pivot = sd.PointF(obj.Attributes.Pivot.X + dx, obj.Attributes.Pivot.Y)
    _layout(obj)
    doc.AddObject(obj, False)
    p.AddSource(obj)
    return obj


def make_group(doc, objs, title="", color=GROUP_COLOR):
    """objs をグループにまとめる（グループの背景をドラッグすれば一緒に動く）．"""
    import System.Drawing as sd
    from Grasshopper.Kernel.Special import GH_Group
    grp = GH_Group()
    grp.CreateAttributes()
    grp.NickName = title
    grp.Colour = sd.Color.FromArgb(*color)
    for obj in objs:
        if obj is not None:
            grp.AddObject(obj.InstanceGuid)
    doc.AddObject(grp, False)
    try:
        from Grasshopper.Kernel import GH_Arrange
        doc.ArrangeObject(grp, GH_Arrange.MoveToBack)
    except Exception:
        pass
    grp.ExpireCaches()
    return grp


def choice_lists(ghenv, names):
    """何もつながっていない入力に，選択肢の Value List（または Boolean Toggle）を作ってつなぐ．

    作ったものはコンポーネントと一緒にグループにまとめる（グループを動かせば一緒に動く）．
    計算中は定義を変えられないので，計算の後に作るよう予約する．コンポーネントごとに 1 回だけ行う．
    """
    comp = ghenv.Component
    if not hasattr(comp, "OnPingDocument"):
        return
    import Grasshopper
    key = str(comp.InstanceGuid)
    if key in _lists_done:
        return
    doc = comp.OnPingDocument()
    if doc is None:
        return
    _lists_done.add(key)
    todo = [p for p in comp.Params.Input
            if p.Name in names and p.SourceCount == 0 and getattr(p, "PersistentDataCount", 0) == 0]
    if not todo:
        return

    def make(d):
        made = []
        for p in todo:
            if p.SourceCount > 0:
                continue
            made.append(attach_left(d, comp, p.Name, make_widget(p.Name)))
        if made:
            try:
                make_group(d, [comp] + made)
            except Exception:
                pass
        comp.ExpireSolution(False)

    _pending.append((doc, make))
    doc.ScheduleSolution(5, Grasshopper.Kernel.GH_Document.GH_ScheduleDelegate(make))


def message(ghenv, text, level="warning"):
    import Grasshopper
    lv = {"error": Grasshopper.Kernel.GH_RuntimeMessageLevel.Error,
          "warning": Grasshopper.Kernel.GH_RuntimeMessageLevel.Warning,
          "remark": Grasshopper.Kernel.GH_RuntimeMessageLevel.Remark}[level]
    ghenv.Component.AddRuntimeMessage(lv, text)


def messages(ghenv, msgs):
    for lv, text in msgs:
        message(ghenv, text, lv)
