"""Rhino の中で使う：gh\\components.json から Script コンポーネントを作り，GH の定義を組み立てる．

コンポーネントのコードには src\\kamikiri を埋め込む（ラッパの「kamikiri import」の区画を置き換える）．
配った .gh は，このリポジトリがない PC（学生の PC）でもそのまま動く．
"""
import hashlib
import json
import os

import Rhino
import Rhino.Geometry as rg

_ready = False
MODULES = ["__init__", "i18n", "nest", "dxf", "geom", "sheet", "gh", "wizard"]      # 読み込む順（i18n はほかが使うので先）
BEGIN, END = "# ==== kamikiri import ====", "# ==== end import ===="


def load_gh():
    global _ready
    if _ready:
        return
    import clr
    Rhino.RhinoApp.GetPlugInObject("Grasshopper").LoadEditor()
    clr.AddReference("Grasshopper")
    clr.AddReference(r"C:\Program Files\Rhino 8\Plug-ins\Grasshopper\Components\RhinoCodePluginGH.gha")
    _ready = True


def embedded_header(root):
    """src\\kamikiri を sys.modules に読み込むコード．同じ版がすでに読み込まれていれば何もしない．"""
    srcs = {}
    for m in MODULES:
        with open(os.path.join(root, "src", "kamikiri", m + ".py"), encoding="utf-8") as f:
            srcs[m] = f.read()
    key = hashlib.sha1("".join(srcs[m] for m in MODULES).encode("utf-8")).hexdigest()[:12]
    lines = [BEGIN + " (embedded {})".format(key),
             "import sys as _sys, types as _types",
             "_KEY = {!r}".format(key),
             "if getattr(_sys.modules.get('kamikiri'), '__embed_key__', None) != _KEY:",
             "    _SRC = {"]
    for m in MODULES:
        lines.append("        {!r}: {!r},".format(m, srcs[m]))
    lines += ["    }",
              "    for _n in {!r}:".format(MODULES),
              "        _full = 'kamikiri' if _n == '__init__' else 'kamikiri.' + _n",
              "        _m = _types.ModuleType(_full)",
              "        _m.__file__ = '<kamikiri embedded>/' + _n + '.py'",
              "        _m.__package__ = 'kamikiri'",
              "        if _n == '__init__':",
              "            _m.__path__ = []",
              "        _sys.modules[_full] = _m",
              "        exec(compile(_SRC[_n], _m.__file__, 'exec'), _m.__dict__)",
              "        if _n != '__init__':",
              "            setattr(_sys.modules['kamikiri'], _n, _m)",
              "    _sys.modules['kamikiri'].__embed_key__ = _KEY",
              END]
    return "\n".join(lines), key


def embed(src, header):
    i, j = src.index(BEGIN), src.index(END)
    return src[:i] + header + src[j + len(END):]


def component_guid(c):
    """コンポーネントの固定の ID（components.json の guid）．プラグインのコンポーネントの ID になるので，
    変えると保存した定義が開けなくなる．名前を変えても変えない．"""
    import System
    return System.Guid(c["guid"])


def icon(file, color, size=24):
    """コンポーネントのアイコン（画像）．形は tools\\icons.py で定義する．color は System.Drawing.Color か (r, g, b)．"""
    import icons
    c = (color.R, color.G, color.B) if hasattr(color, "R") else tuple(color)
    return icons.to_bitmap(icons.shapes(file, c), size)


def icon_svg(file, color):
    """プラグイン用の SVG のアイコン．"""
    import icons
    return icons.to_svg(icons.shapes(file, tuple(color)))


def icon_preview(spec, path):
    """アイコンの見本（実寸と 4 倍）を GH の画面の地の色の上に並べて保存する．"""
    import System.Drawing as sd
    comps = spec["components"]
    W, H = 40 + 130 * len(comps), 190
    bmp = sd.Bitmap(W, H)
    g = sd.Graphics.FromImage(bmp)
    g.Clear(sd.Color.FromArgb(212, 208, 200))
    g.InterpolationMode = sd.Drawing2D.InterpolationMode.NearestNeighbor
    g.PixelOffsetMode = sd.Drawing2D.PixelOffsetMode.Half
    font = sd.Font("Segoe UI", 9.0)
    for k, c in enumerate(comps):
        ic = icon(c["file"], sd.Color.FromArgb(*c["color"]))
        x = 30 + 130 * k
        g.DrawImage(ic, sd.Rectangle(x, 10, 96, 96))
        g.DrawImageUnscaled(ic, x + 36, 120)
        g.DrawString(c["file"].replace("_", " "), font, sd.Brushes.Black, sd.PointF(x + 8, 155))
    g.Dispose()
    bmp.Save(path)
    return path


def clr_type(obj):
    return obj.GetType()


def System_Array(t, items):
    import System
    arr = System.Array.CreateInstance(t, len(items))
    for i, x in enumerate(items):
        arr[i] = x
    return arr


class Factory:
    """components.json の定義から KK コンポーネントを作る．"""

    def __init__(self, root, log):
        load_gh()
        self.root = root
        self.log = log
        self.spec = json.load(open(os.path.join(root, "gh", "components.json"), encoding="utf-8"))
        self.by_file = {c["file"]: c for c in self.spec["components"]}
        self.header, self.key = embedded_header(root)
        log("embedded library", self.key, "({} chars)".format(len(self.header)))

    def make(self, file):
        import System.Drawing as sd
        from Grasshopper.Kernel import GH_ParamAccess
        from RhinoCodePluginGH.Components import Python3Component
        from RhinoCodePluginGH.Parameters import ScriptVariableParam
        c = self.by_file[file]
        src = open(os.path.join(self.root, "gh", c["file"] + ".py"), encoding="utf-8").read()
        src = embed(src, self.header)
        bmp = icon(c["file"], sd.Color.FromArgb(*c["color"]))
        comp = Python3Component.Create(c["file"], src, bmp, True)
        # Script コンポーネントのアイコン（プラグインのアイコンはここから取られる）
        try:
            comp.SetIcon(bmp)
        except Exception as ex:
            ovl = [str(m) for m in clr_type(comp).GetMethods() if m.Name == "SetIcon"]
            self.log("  SetIcon failed:", ex, ovl)
        comp.Name = c["file"].replace("_", " ")
        comp.NickName = c["nick"]
        comp.Description = c["desc"]
        comp.NewInstanceGuid(component_guid(c))
        comp.Category = self.spec["category"]
        comp.SubCategory = c.get("sub", "")
        # 受け渡しの設定を，画面から置いた Script コンポーネントの既定値に合わせる（gh-ansys で確かめた問題）
        ref = Python3Component()
        comp.MarshInputs = True
        comp.MarshOutputs = True
        comp.MarshGuids = ref.MarshGuids
        for name, access, hint, desc in c["inputs"]:
            p = ScriptVariableParam(name)
            p.Name = name
            p.NickName = name
            p.Description = desc
            p.Access = {"list": GH_ParamAccess.list, "tree": GH_ParamAccess.tree}.get(access, GH_ParamAccess.item)
            p.Optional = True
            comp.Params.RegisterInputParam(p)
        for name, desc in c["outputs"]:
            p = ScriptVariableParam(name)
            p.Name = name
            p.NickName = name
            p.Description = desc
            comp.Params.RegisterOutputParam(p)
        comp.Params.OnParametersChanged()
        comp.VariableParameterMaintenance()
        for (name, access, hint, desc), p in zip(c["inputs"], comp.Params.Input):
            if hint:
                cands = {"str": ["str", "string", "String", "System.String"],
                         "Color": ["Color", "Colour", "System.Drawing.Color"]}.get(hint, [hint])
                for h in cands:
                    try:
                        if p.TypeHints.Select(h) is not None:
                            break
                    except Exception:
                        pass
                else:
                    self.log("  type hint not found:", c["file"], name, hint)
        comp.CreateAttributes()
        return comp


class Canvas:
    """GH の定義をコードで組み立てて解く．"""

    def __init__(self, factory):
        from Grasshopper.Kernel import GH_Document
        self.f = factory
        self.doc = GH_Document()
        self.n = 0

    def _place(self, obj, x=None, y=None):
        import System.Drawing as sd
        if obj.Attributes is None:
            obj.CreateAttributes()
        obj.Attributes.Pivot = sd.PointF(x if x is not None else 100 + 260 * self.n, y if y is not None else 100)
        self.n += 1
        self.doc.AddObject(obj, False)
        return obj

    def sb(self, file, x=None, y=None, **values):
        comp = self._place(self.f.make(file), x, y)
        for k, v in values.items():
            self.set(comp, k, v)
        return comp

    def brep_param(self, breps, name, x, y):
        from Grasshopper.Kernel.Parameters import Param_Brep
        from Grasshopper.Kernel.Types import GH_Brep
        p = Param_Brep()
        p.NickName = name
        for b in breps:
            p.PersistentData.Append(GH_Brep(b))
        return self._place(p, x, y)

    def curve_param(self, curves, name, x, y):
        from Grasshopper.Kernel.Parameters import Param_Curve
        from Grasshopper.Kernel.Types import GH_Curve
        p = Param_Curve()
        p.NickName = name
        for c in curves:
            p.PersistentData.Append(GH_Curve(c))
        return self._place(p, x, y)

    @staticmethod
    def param(comp, key, output=False):
        ps = comp.Params.Output if output else comp.Params.Input
        if isinstance(key, int):
            return ps[key]
        for p in ps:
            if p.Name == key or p.NickName == key:
                return p
        raise KeyError(key)

    @staticmethod
    def goo(v):
        from Grasshopper.Kernel import Types as T
        if isinstance(v, bool):
            return T.GH_Boolean(v)
        if isinstance(v, int):
            return T.GH_Integer(v)
        if isinstance(v, float):
            return T.GH_Number(v)
        if isinstance(v, str):
            return T.GH_String(v)
        if isinstance(v, rg.Point3d):
            return T.GH_Point(v)
        raise ValueError("未対応の値：{}".format(type(v)))

    def set(self, comp, key, value):
        p = self.param(comp, key)
        p.PersistentData.Clear()
        if value is None:
            return
        for v in (value if isinstance(value, list) else [value]):
            p.AddPersistentData(self.goo(v))

    def source_of(self, comp, key):
        src = list(self.param(comp, key).Sources)
        return src[0].Attributes.GetTopLevel.DocObject if src else None

    def wire(self, src, out_key, dst, in_key):
        self.param(dst, in_key).AddSource(src if not hasattr(src, "Params") else self.param(src, out_key, output=True))

    def solve(self):
        from Grasshopper.Kernel import GH_SolutionMode
        self.doc.Enabled = True
        self.doc.NewSolution(True, GH_SolutionMode.Silent)

    def out(self, comp, key):
        vals = []
        for g in self.param(comp, key, output=True).VolatileData.AllData(True):
            vals.append(g)
        return vals

    def messages(self):
        from Grasshopper.Kernel import GH_RuntimeMessageLevel as L
        res = []
        for obj in self.doc.Objects:
            if hasattr(obj, "RuntimeMessages"):
                for lv in (L.Error, L.Warning):
                    for m in obj.RuntimeMessages(lv):
                        res.append("{} {}: {}".format(obj.NickName, lv, m))
        return res

    def save(self, path):
        from Grasshopper.Kernel import GH_DocumentIO
        io = GH_DocumentIO(self.doc)
        io.Document = self.doc
        return io.SaveQuiet(path)
