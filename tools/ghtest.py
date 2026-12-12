"""本物の GH の上で例の定義を組み立てて解く（Rhino の中で tools\\rhino_build.py から呼ぶ）．

例のモデル：実寸（mm）の小さな家を面で描いたもの．床，屋根，外壁 4 枚（南に窓），間仕切り 1 枚（扉）．
1/100（scale = 100），板厚 2 mm．保存する build\\Kamikiri_example.gh は学生に配る例になる．
"""
import os
import tempfile

import Rhino.Geometry as rg

TOL = 0.001


def house():
    def srf(plane, outer, holes=()):
        def poly(pts):
            q = [plane.PointAt(u, v) for u, v in pts]
            return rg.PolylineCurve(q + [q[0]])

        crvs = [poly(outer)] + [poly(h) for h in holes]
        return rg.Brep.CreatePlanarBreps(crvs, TOL)[0]

    W, D, Hh = 10000.0, 6000.0, 3000.0
    XY = rg.Plane.WorldXY
    XZ = rg.Plane(rg.Point3d(0, 0, 0), rg.Vector3d(1, 0, 0), rg.Vector3d(0, 0, 1))
    XZn = rg.Plane(rg.Point3d(0, D, 0), rg.Vector3d(1, 0, 0), rg.Vector3d(0, 0, 1))
    YZ = rg.Plane(rg.Point3d(0, 0, 0), rg.Vector3d(0, 1, 0), rg.Vector3d(0, 0, 1))
    YZe = rg.Plane(rg.Point3d(W, 0, 0), rg.Vector3d(0, 1, 0), rg.Vector3d(0, 0, 1))
    YZi = rg.Plane(rg.Point3d(4000, 0, 0), rg.Vector3d(0, 1, 0), rg.Vector3d(0, 0, 1))
    rect = [(0, 0), (W, 0), (W, D), (0, D)]
    floor = srf(XY, rect)
    roof = srf(rg.Plane(rg.Point3d(0, 0, Hh), rg.Vector3d(1, 0, 0), rg.Vector3d(0, 1, 0)), rect)
    south = srf(XZ, [(0, 0), (W, 0), (W, Hh), (0, Hh)], [[(1500, 900), (3500, 900), (3500, 2100), (1500, 2100)],
                                                        [(6000, 900), (8500, 900), (8500, 2100), (6000, 2100)]])
    north = srf(XZn, [(0, 0), (W, 0), (W, Hh), (0, Hh)])
    west = srf(YZ, [(0, 0), (D, 0), (D, Hh), (0, Hh)])
    east = srf(YZe, [(0, 0), (D, 0), (D, Hh), (0, Hh)])
    # 間仕切り：扉（幅 900，高さ 2000）が床に接する
    inner = srf(YZi, [(0, 0), (2000, 0), (2000, 2000), (2900, 2000), (2900, 0), (D, 0), (D, Hh), (0, Hh)])
    return [floor, roof, south, north, west, east, inner]


def snapshot(root, slabs, curves, frames, log, scores=()):
    """確認用の画像：3D（build\\preview_3d.png）と配置（build\\preview_layout.png）．"""
    import Rhino
    import System.Drawing as sd
    doc = Rhino.RhinoDoc.ActiveDoc
    doc.ModelUnitSystem = Rhino.UnitSystem.Millimeters
    ids = [doc.Objects.AddBrep(b) for b in slabs]
    view = doc.Views.ActiveView
    vp = view.ActiveViewport
    view.Maximized = True
    vp.SetProjection(Rhino.Display.DefinedViewportProjection.Perspective, "Perspective", False)
    vp.DisplayMode = Rhino.Display.DisplayModeDescription.FindByName("Shaded")
    vp.SetCameraLocations(rg.Point3d(50, 25, 12), rg.Point3d(-60, -95, 85))
    bb = rg.BoundingBox.Empty
    for b in slabs:
        bb.Union(b.GetBoundingBox(True))
    vp.ZoomBoundingBox(bb)
    doc.Views.Redraw()
    view.CaptureToBitmap(sd.Size(1200, 800)).Save(os.path.join(root, "build", "preview_3d.png"))
    for i in ids:
        doc.Objects.Delete(i, True)
    def add(c, rgb):
        a = Rhino.DocObjects.ObjectAttributes()
        a.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
        a.ObjectColor = sd.Color.FromArgb(*rgb)
        return doc.Objects.AddCurve(c, a)

    scores = list(scores)
    ids = [add(c, (220, 0, 0)) for c in curves] + [add(c, (0, 0, 230)) for c in scores] + \
          [add(c, (90, 90, 90)) for c in frames]
    vp.SetProjection(Rhino.Display.DefinedViewportProjection.Top, "Top", False)
    vp.DisplayMode = Rhino.Display.DisplayModeDescription.FindByName("Wireframe")
    bb = rg.BoundingBox.Empty
    for c in frames:
        bb.Union(c.GetBoundingBox(True))
    vp.ZoomBoundingBox(bb)
    doc.Views.Redraw()
    view.CaptureToBitmap(sd.Size(1200, 850)).Save(os.path.join(root, "build", "preview_layout.png"))
    for i in ids:
        doc.Objects.Delete(i, True)
    log("snapshot saved")


class PluginFactory:
    """インストールしたプラグイン（.gha）からコンポーネントを作る．"""

    def __init__(self, log):
        import rhino_gh
        rhino_gh.load_gh()
        import Grasshopper
        self.proxies = {}
        for p in Grasshopper.Instances.ComponentServer.ObjectProxies:
            if p.Desc.Category == "Kamikiri":
                self.proxies[p.Desc.Name] = p
        log("plugin components:", sorted("{} [{}] {}".format(n, p.Desc.SubCategory, p.Guid)
                                         for n, p in self.proxies.items()))

    def make(self, file):
        return self.proxies[file.replace("_", " ")].CreateInstance()


def canvas_shot(doc, path, log):
    """GH の定義の画面の写し（確認用）．GH のエディタを開き，定義全体が入るよう合わせて，画像にする．"""
    import Grasshopper
    import Rhino
    import System.Drawing as sd
    if Grasshopper.Instances.DocumentEditor is None or not Grasshopper.Instances.DocumentEditor.Visible:
        Rhino.RhinoApp.RunScript("_-Grasshopper _Window _Show _Enter", False)
    ed = Grasshopper.Instances.DocumentEditor
    canvas = Grasshopper.Instances.ActiveCanvas
    if ed is None or canvas is None:
        log("canvas shot: no editor")
        return
    ed.WindowState = __import__("System").Windows.Forms.FormWindowState.Normal
    ed.Size = sd.Size(1700, 900)
    Grasshopper.Instances.DocumentServer.AddDocument(doc)
    canvas.Document = doc
    bb = doc.BoundingBox(False)
    vp = canvas.Viewport
    z = min(canvas.Width / (bb.Width + 80.0), canvas.Height / (bb.Height + 80.0))
    vp.Zoom = float(z)
    vp.Tx = float(-bb.Left * z + 40 * z) if hasattr(vp, "Tx") else 0
    try:
        vp.MidPoint = sd.PointF(bb.Left + bb.Width / 2.0, bb.Top + bb.Height / 2.0)
    except Exception:
        pass
    canvas.Refresh()
    Rhino.RhinoApp.Wait()
    bmp = sd.Bitmap(canvas.Width, canvas.Height)
    canvas.DrawToBitmap(bmp, sd.Rectangle(0, 0, canvas.Width, canvas.Height))
    bmp.Save(path)
    log("canvas shot:", path, canvas.Width, canvas.Height, "zoom {:.2f}".format(z))
    # ツールバー：Kamikiri のタブを開いて，エディタ全体を写す
    try:
        ribbon = None
        for name in ("Ribbon", "m_ribbon", "_ribbon"):
            p = ed.GetType().GetProperty(name) or None
            if p is not None:
                ribbon = p.GetValue(ed)
                break
        if ribbon is None:
            from System.Reflection import BindingFlags as BF
            for f in ed.GetType().GetFields(BF.Instance | BF.NonPublic | BF.Public):
                if "Ribbon" in f.FieldType.Name:
                    ribbon = f.GetValue(ed)
                    break
        if ribbon is not None:
            tabs = list(ribbon.Tabs)
            tab = [t for t in tabs if str(t.NameFull if hasattr(t, "NameFull") else t.Name).startswith("Kamikiri")]
            log("ribbon tabs:", len(tabs), "kamikiri tab:", bool(tab))
            if tab:
                ribbon.ActiveTab = tab[0]
                ribbon.Invalidate()
        Rhino.RhinoApp.Wait()
        eb = sd.Bitmap(ed.Width, ed.Height)
        ed.DrawToBitmap(eb, sd.Rectangle(0, 0, ed.Width, ed.Height))
        rp = path.replace(".png", "_editor.png")
        eb.Save(rp)
        log("editor shot:", rp)
    except Exception as ex:
        log("editor shot error:", ex)


def score_lines():
    """南の壁（y=0，面の中心）に描いた目地の線（実寸）．"""
    return [rg.LineCurve(rg.Point3d(0, 0, 300), rg.Point3d(10000, 0, 300)),
            rg.LineCurve(rg.Point3d(0, 0, 1500), rg.Point3d(10000, 0, 1500))]


def run(root, log, use_plugin=False):
    from rhino_gh import Canvas, Factory
    from kamikiri import dxf, geom, gh as G

    if use_plugin:
        pf = PluginFactory(log)
        if len(pf.proxies) != len(cv_spec(root)):
            log("plugin not loaded: found", list(pf.proxies))
            return False
        cv = Canvas(pf)
    else:
        cv = Canvas(Factory(root, log))
    model = cv.brep_param(house(), "model", 60, 200)
    board = cv.sb("KK_Board", 300, 160, scale=100.0)          # t は Value List（既定 2 mm）
    cv.wire(model, None, board, "G")
    scores = cv.curve_param(score_lines(), "score", 60, 300)
    cv.wire(scores, None, board, "score")
    joint = cv.sb("KK_Joint", 620, 160)
    cv.wire(board, "B", joint, "B")
    layout = cv.sb("KK_Layout", 940, 160)
    cv.wire(joint, "J", layout, "B")
    export = cv.sb("KK_Export", 1260, 160)
    cv.wire(layout, "L", export, "L")
    cv.solve()

    # コンポーネントが埋め込み版の kamikiri に差し替えたので，そちらを使う
    import sys
    G, dxf, geom = sys.modules["kamikiri.gh"], sys.modules["kamikiri.dxf"], sys.modules["kamikiri.geom"]
    log("kamikiri in use:", getattr(sys.modules["kamikiri"], "__embed_key__", "src"))

    # 選択肢の Value List と Toggle（GH は計算の後に作る．ここでは手で実行する）
    log("pending choice lists:", len(G._pending))
    for d, make in list(G._pending):
        make(d)
    # 自動でつなぐのは t，run と色見本（cutcol，scorecol）だけ（ほかは既定値のまま，何もつながない）
    lists = {"t": cv.source_of(board, "t"), "run": cv.source_of(export, "run"),
             "cutcol": cv.source_of(export, "cutcol"), "scorecol": cv.source_of(export, "scorecol")}
    names = {k: (type(v).__name__ if v is not None else None) for k, v in lists.items()}
    others = [(c.NickName, k) for c, ks in ((board, ["mode", "side"]), (joint, ["rule", "cross", "tabs"]),
                                            (export, ["frame"]))
              for k in ks if cv.source_of(c, k) is not None]
    sw = [lists[k] for k in ("cutcol", "scorecol")]
    ok_sw = all(s is not None and hasattr(s, "SwatchColour") for s in sw) and \
        (sw[0].SwatchColour.R, sw[0].SwatchColour.B, sw[1].SwatchColour.R, sw[1].SwatchColour.B) == (255, 0, 0, 255)
    log("swatches (red, blue):", "OK" if ok_sw else "NG")
    ok_lists = all(v is not None for v in lists.values()) and not others and ok_sw
    log("choice lists:", names, "others:", others, "->", "OK" if ok_lists else "NG")

    # 自動でつないだ入力が，コンポーネントと同じグループに入っているか
    from Grasshopper.Kernel.Special import GH_Group
    groups = [o for o in cv.doc.Objects if isinstance(o, GH_Group)]
    ok_grp = True
    for comp, keys in ((board, ["t"]), (export, ["cutcol", "scorecol", "run"])):
        want = set([str(comp.InstanceGuid)] + [str(lists[k].InstanceGuid) for k in keys])
        hit = [g for g in groups if want <= set(str(x) for x in g.ObjectIDs)]
        log("group for", comp.NickName, ":", "OK" if hit else "NG", "({} members)".format(len(hit[0].ObjectIDs) if hit else 0))
        ok_grp &= bool(hit)
    ok_lists = ok_lists and ok_grp
    cv.solve()

    def vals(comp, key):
        return [G.unwrap(g) for g in cv.out(comp, key)]

    msgs = cv.messages()
    for m in msgs:
        log("  message:", m)
    boards = vals(board, "B")
    S0 = vals(board, "S")
    J = vals(joint, "J")
    S1 = vals(joint, "S")
    log("KK_Board info:", vals(board, "info"))
    log("KK_Joint info:", vals(joint, "info"))
    ok_n = len(boards) == 7
    # 切り込み線：南の壁の 2 本．z=1500 の線は窓で 3 本に分かれる → 4 本
    nsc = len(vals(joint, "Sc"))
    ok_sc = nsc == 4 and len(vals(board, "Sc")) == 4
    log("score lines after joint:", nsc, "->", "OK" if ok_sc else "NG")

    # ほぞなし：板の体積の合計が，KK Board の立体の和集合の体積と一致する（重なりを除いただけ）
    u = rg.Brep.CreateBooleanUnion(S0, TOL) if S0 else None
    Vu = sum(geom.volume(b) for b in u) if u else -1.0
    V1 = sum(geom.volume(b) for b in S1)
    ok_vol = abs(V1 - Vu) < 1e-6 * Vu + 0.05
    log("volume: union of KK_Board slabs {:.4f}, sum of KK_Joint slabs {:.4f} ->".format(Vu, V1), "OK" if ok_vol else "NG")

    # 名前の TextDot がプレビューできる形で出ているか
    tg = cv.out(joint, "tag")
    log("tag goo:", type(tg[0]).__name__ if tg else None,
        "preview:", hasattr(tg[0], "DrawViewportWires") if tg else None)

    # ほぞを付けて解き直す
    cv.set(joint, "tabs", True)
    cv.solve()
    J2 = vals(joint, "J")
    info2 = vals(joint, "info")
    msgs2 = cv.messages()
    log("KK_Joint info (tabs):", info2)
    ok_tabs = any("ほぞ" in s and not s.endswith("ほぞ 0 個") for s in info2) and \
        not [m for m in msgs2 if m.startswith("Joint") and ("重なり" in m or "Error" in m)]

    # 配置と DXF
    L = vals(layout, "L")[0]
    C = cv.out(layout, "C")
    info_l = vals(layout, "info")
    log("KK_Layout info:", info_l)
    folder = tempfile.mkdtemp(prefix="kamikiri_gh_")
    cv.set(export, "folder", folder)
    lists["run"].Value = True
    lists["run"].ExpireSolution(False)
    cv.solve()
    files = vals(export, "files")
    log("KK_Export info:", vals(export, "info"))
    ncut = nsc_dxf = 0
    for p in files:
        ents, _ = dxf.read(p)
        ncut += len([e for e in ents if e["layer"] == "CUT" and e.get("color") == 1])
        nsc_dxf += len([e for e in ents if e["layer"] == "SCORE" and e.get("color") == 5])
    Sc = cv.out(layout, "Sc")
    ok_dxf = len(files) == len(L.sheets) >= 1 and ncut == len(C) and nsc_dxf == len(Sc) > 0 and ok_sc
    log("dxf: {} files, CUT(red) {} / {} curves, SCORE(blue) {} / {} curves ->".format(
        len(files), ncut, len(C), nsc_dxf, len(Sc)), "OK" if ok_dxf else "NG")

    try:
        snapshot(root, vals(joint, "S"), [G.unwrap(c) for c in C], [G.unwrap(f) for f in cv.out(layout, "F")], log,
                 [G.unwrap(c) for c in cv.out(layout, "Sc")])
    except Exception as ex:
        log("snapshot error:", ex)

    msgs3 = cv.messages()
    ok_msg = not [m for m in msgs3 if "Error" in m]
    for m in msgs3:
        log("  message:", m)

    # 例として保存：書き出しは止め，保存先は既定（Rhino のファイルの場所）に戻す
    lists["run"].Value = False
    cv.set(export, "folder", None)
    cv.solve()
    t_items = [it.Name for it in lists["t"].ListItems] if hasattr(lists["t"], "ListItems") else []
    ok_t = t_items == ["1 mm", "2 mm", "3 mm", "5 mm", "7 mm"] and "板厚 2 mm" in vals(board, "info")
    log("t value list:", t_items, vals(board, "info"), "->", "OK" if ok_t else "NG")
    ok_lists = ok_lists and ok_t
    # プラグイン版の例を配る（スクリプト版は確認用）
    path = os.path.join(root, "build", "Kamikiri_example.gh" if use_plugin else "Kamikiri_example_script.gh")
    ok = ok_lists and ok_n and ok_vol and ok_tabs and ok_dxf and ok_msg
    log("ghtest: boards {} vol {} tabs {} dxf {} msgs {}".format(ok_n, ok_vol, ok_tabs, ok_dxf, ok_msg))
    log("saved:", path, cv.save(path))
    try:
        canvas_shot(cv.doc, os.path.join(root, "build", "preview_canvas{}.png".format("" if use_plugin else "_script")), log)
    except Exception as ex:
        log("canvas shot error:", ex)
    ok_w = wizard_test(root, log, cv.f, use_plugin)
    return ok and ok_w


def cv_spec(root):
    import json
    return json.load(open(os.path.join(root, "gh", "components.json"), encoding="utf-8"))["components"]


WIZ_ANSWERS = {"model": "surface", "side": "center", "scale": "100", "t": "3", "rule": "wall", "cross": "halve",
               "tabs": "yes", "sheet": "A3", "score": "yes", "scale_value": "150"}


def wizard_test(root, log, factory, use_plugin):
    """KK Start：アンケートの画面（自動で答えて閉じる）と，答えから組み立てた定義を解く．"""
    import sys
    from rhino_gh import Canvas
    from Grasshopper.Kernel.Types import GH_Brep, GH_Curve
    from Grasshopper.Kernel.Special import GH_Group
    W, G = sys.modules["kamikiri.wizard"], sys.modules["kamikiri.gh"]
    sfx = "" if use_plugin else "_script"
    ans = dict(WIZ_ANSWERS)
    # 画面：開いて写し，答えを入れて閉じる
    ok_dlg = False
    try:
        got = W.ask(auto={"answers": ans, "shot": os.path.join(root, "build", "preview_wizard{}.png".format(sfx))})
        ok_dlg = got == ans
        log("wizard dialog:", got, "->", "OK" if ok_dlg else "NG")
    except Exception as ex:
        import traceback
        log("wizard dialog error:", traceback.format_exc())
    # 組み立て
    cv = Canvas(factory)
    start = cv.sb("KK_Start", 60, 100)
    built = W.build(cv.doc, 300, 360, ans, make=lambda name: factory.make(name.replace(" ", "_")))
    for b in house():
        built["model"].PersistentData.Append(GH_Brep(b))
    for c in score_lines():
        built["score"].PersistentData.Append(GH_Curve(c))
    cv.solve()

    def vals(comp, key):
        return [G.unwrap(g) for g in cv.out(comp, key)]

    s = W.settings(ans)
    srcs = {k: cv.source_of(built["board"], k) for k in ("t", "scale", "mode", "side")}
    srcs.update({k: cv.source_of(built["joint"], k) for k in ("rule", "cross", "tabs")})
    srcs.update({k: cv.source_of(built["layout"], k) for k in ("W", "H")})
    srcs.update({k: cv.source_of(built["export"], k) for k in ("cutcol", "scorecol", "run")})
    missing = [k for k, v in srcs.items() if v is None]
    binfo, jinfo = vals(built["board"], "info"), vals(built["joint"], "info")
    linfo, einfo = vals(built["layout"], "info"), vals(built["export"], "info")
    log("wizard: board", binfo)
    log("wizard: joint", jinfo)
    log("wizard: layout", linfo)
    log("wizard: export", einfo)
    msgs = [m for m in cv.messages() if "Error" in m]
    for m in cv.messages():
        log("  message:", m)
    groups = [o for o in cv.doc.Objects if isinstance(o, GH_Group)]
    ntabs = 0
    for line in jinfo:
        if "ほぞ" in line:
            import re
            mm = re.search(r"ほぞ (\d+) 個", line)
            ntabs = int(mm.group(1)) if mm else 0
    nboards = len(vals(built["board"], "B"))
    checks = {
        "widgets": not missing,
        "t": "板厚 3 mm" in binfo,
        "boards": nboards == 7,
        "tabs": ntabs > 0,
        "sheet": any("420 × 297" in x for x in linfo),
        "score": len(vals(built["joint"], "Sc")) > 0,
        "run off": "run を True" in (einfo[0] if einfo else ""),
        "groups": len(groups) == 5,
        "no error": not msgs,
        "side": s["board"].get("side") == "center",
    }
    log("wizard build:", checks, "missing:", missing)
    ok_build = all(checks.values())
    path = os.path.join(root, "build", "Kamikiri_start{}.gh".format(sfx))
    log("saved:", path, cv.save(path))
    try:
        canvas_shot(cv.doc, os.path.join(root, "build", "preview_start{}.png".format(sfx)), log)
    except Exception as ex:
        log("canvas shot error:", ex)
    ok_flow = wizard_flow(root, log, factory, sfx)
    log("wizard: dialog {} build {} flow {}".format(ok_dlg, ok_build, ok_flow))
    return ok_dlg and ok_build and ok_flow


def wizard_flow(root, log, factory, sfx):
    """置いてから組み上がるまでの実際の流れ：GH の画面に出した定義に KK Start を置いて解くと，
    計算の後でアンケートが開き（自動で答える），その答えの値で定義が組み上がること．"""
    import sys
    import time
    import Grasshopper
    import Rhino
    from Grasshopper.Kernel import GH_Document
    W = sys.modules["kamikiri.wizard"]
    ans = dict(WIZ_ANSWERS)
    ans.update({"t": "3", "sheet": "A4", "rule": "floor", "score": "no",
                "scale": "custom", "scale_value": "150"})       # 縮尺は欄に入れた 1/150
    canvas = Grasshopper.Instances.ActiveCanvas
    if canvas is None:
        log("wizard flow: no canvas")
        return False
    doc = GH_Document()
    start = factory.make("KK_Start")
    start.NewInstanceGuid()         # Script 版は作るたびに同じ ID なので，画面から置いたときと同じく新しい ID にする
    start.CreateAttributes()
    start.Attributes.Pivot = __import__("System").Drawing.PointF(100, 100)
    doc.AddObject(start, False)
    Grasshopper.Instances.DocumentServer.AddDocument(doc)
    canvas.Document = doc
    old = os.environ.pop("KAMIKIRI_NO_DIALOG", None)
    W._AUTO = {"answers": ans, "shot": os.path.join(root, "build", "preview_wizard_flow{}.png".format(sfx))}
    n0 = len(W._built)
    try:
        doc.Enabled = True
        doc.NewSolution(False)
        t0 = time.time()
        while len(W._built) == n0 and time.time() - t0 < 30:
            Rhino.RhinoApp.Wait()
            time.sleep(0.05)
        for _ in range(20):             # 組み上がった定義を解かせる
            Rhino.RhinoApp.Wait()
            time.sleep(0.05)
    finally:
        W._AUTO = None
        if old is not None:
            os.environ["KAMIKIRI_NO_DIALOG"] = old
    if len(W._built) == n0:
        log("wizard flow: nothing was built", W._errors[-1:] if W._errors else "", "trace:", W._trace[-6:],
            "module same:", W is sys.modules.get("kamikiri.wizard"),
            "start messages:", [str(m) for m in start.RuntimeMessages(Grasshopper.Kernel.GH_RuntimeMessageLevel.Error)])
        return False
    got, out = W._built[-1]
    tsrc = [s.Attributes.GetTopLevel.DocObject for s in
            [p for p in out["board"].Params.Input if p.Name == "t"][0].Sources]
    tsel = tsrc[0].FirstSelectedItem.Name if tsrc and hasattr(tsrc[0], "FirstSelectedItem") else None
    wsrc = [s.Attributes.GetTopLevel.DocObject for s in
            [p for p in out["layout"].Params.Input if p.Name == "W"][0].Sources]
    wval = float(str(wsrc[0].Slider.Value)) if wsrc else None
    ssrc = [s.Attributes.GetTopLevel.DocObject for s in
            [p for p in out["board"].Params.Input if p.Name == "scale"][0].Sources]
    ssel = ssrc[0].FirstSelectedItem if ssrc and hasattr(ssrc[0], "FirstSelectedItem") else None
    ssel = (ssel.Name, ssel.Expression) if ssel is not None else None
    btn = [p for p in start.Params.Input if p.Name == "ask"][0].SourceCount == 1
    doc.NewSolution(True)
    binfo = [str(G_unwrap(g)) for g in [p for p in out["board"].Params.Output if p.Name == "info"][0].VolatileData.AllData(True)]
    checks = {"answers": got == ans, "t list 3 mm": tsel == "3 mm", "W 297": wval == 297.0, "ask button": btn,
              "scale 1/150": ssel is not None and ssel[0] == "1/150" and float(ssel[1]) == 150.0,
              "in canvas doc": any(o.InstanceGuid == out["board"].InstanceGuid for o in doc.Objects)}
    log("wizard flow:", checks, "t:", tsel, "W:", wval, "scale:", ssel, "got:", got)
    # 開き直して「今ある定義の設定を変える」：板厚 5 mm，1/200．定義は増えず，値だけ変わる
    def boards():
        return [o for o in doc.Objects if getattr(o, "Name", "") == "KK Board"]

    def sel(comp, name):
        s = W._source(comp, name)
        return s.FirstSelectedItem.Name if s is not None and hasattr(s, "FirstSelectedItem") else None

    W._AUTO = {"answers": {"t": "5", "scale": "200", "_target": "update"},
               "shot": os.path.join(root, "build", "preview_wizard_update{}.png".format(sfx))}
    try:
        W.open_dialog(doc, start)
        got2 = W._built[-1][0]
        b = boards()
        panels = [str(o.UserText) for o in doc.Objects if hasattr(o, "UserText")
                  and str(o.UserText).startswith("アンケートの答え")]
        upd = {"one board": len(b) == 1, "t 5 mm": sel(b[0], "t") == "5 mm", "scale 1/200": sel(b[0], "scale") == "1/200",
               "kept A4 (read back)": got2.get("sheet") == "A4", "kept tabs (read back)": got2.get("tabs") == "yes",
               "summary": any("t = 5" in p for p in panels)}
        log("wizard update:", upd, "got:", got2)
        # もう一組
        W._AUTO = {"answers": {"_target": "new"}}
        W.open_dialog(doc, start)
        upd["new set"] = len(boards()) == 2
        log("wizard new set:", len(boards()))
    finally:
        W._AUTO = None
    checks.update(upd)
    try:
        bmp = __import__("System").Drawing.Bitmap(canvas.Width, canvas.Height)
        canvas.Refresh()
        canvas.DrawToBitmap(bmp, __import__("System").Drawing.Rectangle(0, 0, canvas.Width, canvas.Height))
        bmp.Save(os.path.join(root, "build", "preview_flow{}.png".format(sfx)))
    except Exception as ex:
        log("flow shot error:", ex)
    return all(checks.values())


def G_unwrap(g):
    import sys
    return sys.modules["kamikiri.gh"].unwrap(g)
