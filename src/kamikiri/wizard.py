"""KK Start：アンケートに答えると，Kamikiri の定義（板にする → 納まり → シートに並べる → DXF）を組み立てる．

質問と答えの対応（QUESTIONS，settings，summary）は Rhino なしで使える（tests/test_core.py で確かめる）．
画面（ask）と組み立て（build）は Rhino と Grasshopper の中でだけ使う．
"""
from kamikiri.i18n import T

# 質問．options は (答えの値, 画面に出す文)．when は「この質問を聞く条件」(質問, 答えの値の組)
QUESTIONS = [
    dict(key="model", q=T("Rhino のモデルはどう描いたか", "How did you draw the model in Rhino?"),
         options=[("surface", T("壁や床を 1 枚ずつの面で描いた", "Walls and floors as single surfaces")),
                  ("solid", T("壁や床を，厚みのある直方体（ソリッド）で描いた", "Walls and floors as boxes with thickness (solids)")),
                  ("volume", T("建物の外形を 1 つの塊（閉じた立体）で描いた", "The building as one closed mass (volume)")),
                  ("auto", T("いろいろ混ざっている（自動で見分ける）", "A mix of these (detect automatically)"))]),
    dict(key="side", q=T("面は壁のどこを描いたか", "Which part of the wall do the surfaces represent?"), when=("model", ("surface", "auto")),
         options=[("center", T("壁の中心（壁芯）", "The wall centre line")),
                  ("outer", T("壁の外側の面（外形）", "The outer face of the wall")),
                  ("inner", T("壁の内側の面（内法）", "The inner face of the wall"))],
         hint=T("面の向き（法線）が建物の外を向いているときの答え．\n向きは Rhino の Dir コマンドで確かめる", "Assumes the surface normals point out of the building.\nCheck them with the Dir command in Rhino")),
    dict(key="scale", q=T("何分の 1 の模型をつくるか", "What is the model scale?"),
         options=[("50", "1/50"), ("100", "1/100"), ("200", "1/200"), ("300", "1/300"),
                  ("1", T("モデルを模型の寸法（mm）で描いた", "The model is drawn at model size (mm)")), ("custom", T("そのほか（下の欄に 1/○ の○を入れる）", "Other (enter N of 1/N in the box below)"))], default=1,
         free="scale_value",
         hint=T("Rhino の単位は mm にしておく", "Set the Rhino units to mm")),
    dict(key="t", q=T("スチレンボードの厚さ", "Styrene board thickness"),
         options=[("1", "1 mm"), ("2", "2 mm"), ("3", "3 mm"), ("5", "5 mm"), ("7", "7 mm")], default=1,
         hint=T("部位ごとに厚さを変えるときは，組み上がった後に t に数のリストをつなぐ", "To use different thicknesses for different parts, connect a list of numbers to t afterwards")),
    dict(key="rule", q=T("壁と床（屋根）が突き当たるところは，どちらを端まで通すか", "Where walls meet floors (roofs), which runs through?"),
         options=[("floor", T("床と屋根を通す（壁は床の上に立つ）", "Floors and roofs run through (walls stand on the floor)")),
                  ("wall", T("壁を通す（床と屋根は壁の間に入る）", "Walls run through (floors and roofs fit between walls)"))]),
    dict(key="cross", q=T("壁どうしが十字に交わるところはどう組むか", "How should crossing walls be joined?"),
         options=[("split", T("片方の壁を切り分けて，突き付けて貼る", "Split one wall and glue it butt-jointed")),
                  ("halve", T("両方の壁に切り込みを入れて差し込む（相欠き）", "Slot both walls and slide them together (half-lap)"))]),
    dict(key="tabs", q=T("組み立てやすくするため，板の端に凸凹（ほぞ）を付けるか", "Add tabs and slots on board edges for easier assembly?"),
         options=[("no", T("付けない（貼るだけ）", "No (glue only)")),
                  ("yes", T("付ける（差し込むと位置が決まる）", "Yes (parts locate themselves when inserted)"))]),
    dict(key="sheet", q=T("加工機に入れるスチレンボードの大きさ", "Size of the styrene board sheet for the laser cutter"),
         options=[("A2", T("A2（594 × 420 mm）", "A2 (594 x 420 mm)")), ("A3", T("A3（420 × 297 mm）", "A3 (420 x 297 mm)")), ("A4", T("A4（297 × 210 mm）", "A4 (297 x 210 mm)")),
                  ("B2", T("B2（728 × 515 mm）", "B2 (728 x 515 mm)"))],
         hint=T("加工機の作業範囲に入る大きさを選ぶ．\n組み上がった後に W，H で細かく変えられる", "Choose a size that fits the cutter's work area.\nYou can fine-tune it later with W and H")),
    dict(key="score", q=T("目地や窓枠など，貫通させずに浅く彫る線（切り込み線）を使うか", "Use score lines (shallow engraved lines such as joints or window frames)?"),
         options=[("no", T("使わない", "No")),
                  ("yes", T("使う（線は自分で Rhino の板の表面に描く）", "Yes (draw the lines yourself on the board faces in Rhino)"))]),
]
# DXF の線の色は聞かない．KK Export の cutcol，scorecol にいつも色見本（既定 赤，青）を付け，使い手が色を変える
SHEETS = {"A2": (594.0, 420.0), "A3": (420.0, 297.0), "A4": (297.0, 210.0), "B2": (728.0, 515.0)}
SIDE = {"center": "center", "outer": "back", "inner": "front"}    # 法線が外向きのとき
SUMMARY_HEADS = ("アンケートの答え", "Questionnaire answers")      # 答えのまとめのパネルの頭（どちらの言語で作ったものも見つける）


def question(key):
    return [q for q in QUESTIONS if q["key"] == key][0]


FREE_DEFAULT = {"scale_value": "150"}        # 任意の値の欄の初期値


def defaults():
    d = {q["key"]: q["options"][q.get("default", 0)][0] for q in QUESTIONS}
    d.update(FREE_DEFAULT)
    return d


def scale_of(a):
    """縮尺の分母．そのほかを選んだときは欄の数（正の数でなければ ValueError）．"""
    if a["scale"] != "custom":
        return float(a["scale"])
    try:
        v = float(str(a.get("scale_value", "")).strip())
    except ValueError:
        raise ValueError(T("縮尺の欄には数を入れる（1/150 なら 150）", "Enter a number in the scale box (150 for 1/150)"))
    if v <= 0:
        raise ValueError(T("縮尺の欄には正の数を入れる（1/150 なら 150）", "Enter a positive number in the scale box (150 for 1/150)"))
    return v


def asked(q, ans):
    """この答えのとき，質問 q を聞くか．"""
    w = q.get("when")
    return w is None or ans.get(w[0]) in w[1]


def settings(ans):
    """答えを各コンポーネントの入力の値にする．聞かなかった入力は含めない（既定値のまま）．"""
    a = dict(defaults())
    a.update(ans or {})
    board = {"t": float(a["t"]), "scale": scale_of(a), "mode": a["model"]}
    if asked(question("side"), a):
        board["side"] = SIDE[a["side"]]
    W, H = SHEETS[a["sheet"]]
    return {"board": board,
            "joint": {"rule": a["rule"], "cross": a["cross"], "tabs": a["tabs"] == "yes"},
            "layout": {"W": W, "H": H},
            "score": a["score"] == "yes"}


def summary(ans):
    """答えのまとめ（画面のパネルに出す）．1 行に 1 つの質問．"""
    a = dict(defaults())
    a.update(ans or {})
    s = settings(a)
    names = {"model": "mode = {}".format(s["board"]["mode"]),
             "side": "side = {}".format(s["board"].get("side")),
             "scale": "scale = {:g}".format(s["board"]["scale"]),
             "t": "t = {:g}".format(s["board"]["t"]),
             "rule": "rule = {}".format(s["joint"]["rule"]),
             "cross": "cross = {}".format(s["joint"]["cross"]),
             "tabs": "tabs = {}".format(s["joint"]["tabs"]),
             "sheet": T("W = {:g}，H = {:g}", "W = {:g}, H = {:g}").format(s["layout"]["W"], s["layout"]["H"]),
             "score": T("切り込み線の入力を{}", "score input {}").format(T("置く", "added") if s["score"] else T("置かない", "not added"))}
    lines = [T("アンケートの答え（→ 入った値）", "Questionnaire answers (-> values set)")]
    for q in QUESTIONS:
        if not asked(q, a):
            continue
        text = dict(q["options"])[a[q["key"]]]
        if q["key"] == "scale" and a["scale"] == "custom":
            text = "1/{:g}".format(s["board"]["scale"])
        lines.append(T("・{}：{}（→ {}）", "- {}: {} (-> {})").format(q["q"], text, names[q["key"]]))
    return lines


# ---------------------------------------------------------------- 画面（Rhino の中）
def ask(initial=None, auto=None, existing=False):
    """アンケートの画面を開き，答え（dict）を返す．やめたときは None．

    auto は確かめ用：{"answers": {...}, "shot": 画像のパス} を与えると，開いて 1 秒後に画面を写し，その答えで閉じる．
    """
    import Eto.Drawing as ed
    import Eto.Forms as ef

    a = dict(defaults())
    a.update(initial or {})
    dlg = ef.Dialog()
    dlg.Title = T("Kamikiri：はじめの設定", "Kamikiri: setup")
    dlg.Resizable = True
    dlg.Topmost = True
    result = {"ok": False}
    radios = {}
    rows = {}
    frees = {}

    lay = ef.DynamicLayout()
    lay.Padding = ed.Padding(14)
    lay.Spacing = ed.Size(6, 4)
    head = ef.Label()
    head.Text = T("質問に答えて「組み立てる」を押すと，Kamikiri の定義\n（板にする → 納まり → シートに並べる → DXF）が組み上がる．\n答えた値は，組み上がった後に部品で変えられる．", "Answer the questions and press Build to create a Kamikiri definition\n(boards -> joints -> sheet layout -> DXF).\nYou can change the values afterwards with the attached controls.")
    lay.AddRow(head)
    target = None
    if existing:            # 定義がすでにあるとき：その設定を変えるか，もう一組組み立てるか
        tb = ef.DynamicLayout()
        tb.Spacing = ed.Size(4, 2)
        tt = ef.Label()
        tt.Text = T("この定義には，Kamikiri の定義がすでにある．", "This document already has a Kamikiri definition.")
        tt.Font = ed.Font(ed.SystemFont.Bold, 10)
        tb.AddRow(tt)
        target = ef.RadioButtonList()
        target.Orientation = ef.Orientation.Vertical
        target.Items.Add(T("今ある定義の設定を変える（モデルはそのまま．下の答えは今の値）", "Change the settings of the existing definition (the model is kept; the answers below are the current values)"))
        target.Items.Add(T("新しい定義をもう一組，下に組み立てる（モデルは空）", "Build another definition below (with an empty model)"))
        target.SelectedIndex = 0
        tb.AddRow(target)
        lay.AddRow(tb)
    for k, q in enumerate(QUESTIONS):
        box = ef.DynamicLayout()
        box.Spacing = ed.Size(4, 2)
        title = ef.Label()
        title.Text = T("{}．{}", "{}. {}").format(k + 1, q["q"])
        title.Font = ed.Font(ed.SystemFont.Bold, 10)
        box.AddRow(title)
        rb = ef.RadioButtonList()
        rb.Orientation = ef.Orientation.Vertical
        rb.Spacing = ed.Size(4, 2)
        for _, text in q["options"]:
            rb.Items.Add(text)
        rb.SelectedIndex = [v for v, _ in q["options"]].index(a[q["key"]])
        box.AddRow(rb)
        if q.get("free"):               # 任意の値の欄（選ぶと「そのほか」になる）
            ns = ef.NumericStepper()
            ns.MinValue = 1
            ns.MaxValue = 100000
            ns.DecimalPlaces = 0
            ns.MaxDecimalPlaces = 2
            ns.Value = float(a[q["free"]])
            ns.Width = 110
            k_custom = [v for v, _ in q["options"]].index("custom")

            def to_custom(*_, rb=rb, k=k_custom):
                rb.SelectedIndex = k

            ns.ValueChanged += to_custom
            lab = ef.Label()
            lab.Text = T("そのほかの縮尺　1 /", "Other scale  1 /")
            free_row = ef.DynamicLayout()
            free_row.Spacing = ed.Size(6, 0)
            free_row.AddRow(lab, ns, None)
            box.AddRow(free_row)
            frees[q["free"]] = ns
        if q.get("hint"):
            hint = ef.Label()
            hint.Text = q["hint"]
            hint.TextColor = ed.Colors.DimGray
            hint.Wrap = ef.WrapMode.Word
            box.AddRow(hint)
        lay.AddRow(box)
        radios[q["key"]] = rb
        rows[q["key"]] = box

    def current():
        cur = {q["key"]: q["options"][max(0, radios[q["key"]].SelectedIndex)][0] for q in QUESTIONS}
        for k, ns in frees.items():
            cur[k] = "{:g}".format(float(ns.Value))
        if target is not None:
            cur["_target"] = "update" if target.SelectedIndex == 0 else "new"
        return cur

    def refresh(*_):
        cur = current()
        for q in QUESTIONS:
            rows[q["key"]].Enabled = asked(q, cur)

    for rb in radios.values():
        rb.SelectedIndexChanged += refresh
    refresh()

    scroll = ef.Scrollable()
    scroll.Content = lay
    scroll.ExpandContentWidth = True

    ok = ef.Button()
    ok.Text = T("組み立てる", "Build")
    cancel = ef.Button()
    cancel.Text = T("やめる", "Cancel")

    def on_ok(*_):
        result["ok"] = True
        result["answers"] = current()
        dlg.Close()

    def on_cancel(*_):
        dlg.Close()

    ok.Click += on_ok
    cancel.Click += on_cancel
    if target is not None:
        def on_target(*_):
            ok.Text = T("設定を変える", "Change settings") if target.SelectedIndex == 0 else T("組み立てる", "Build")
        target.SelectedIndexChanged += on_target
        on_target()
    buttons = ef.DynamicLayout()
    buttons.Padding = ed.Padding(14, 8)
    buttons.Spacing = ed.Size(8, 0)
    buttons.AddRow(None, cancel, ok)
    # 質問の欄だけが伸び縮みし，ボタンの行はいつも下に見えるようにする
    table = ef.TableLayout()
    row = ef.TableRow(ef.TableCell(scroll, True))
    row.ScaleHeight = True
    table.Rows.Add(row)
    table.Rows.Add(ef.TableRow(ef.TableCell(buttons, True)))
    dlg.Content = table
    dlg.AbortButton = cancel        # Enter で勝手に組み立てないよう，既定のボタンは置かない
    h = 780
    try:                            # 画面に収まる高さにする
        wa = ef.Screen.PrimaryScreen.WorkingArea
        h = int(min(h, wa.Height - 120))
    except Exception:
        pass
    dlg.MinimumSize = ed.Size(480, 360)
    dlg.ClientSize = ed.Size(580, max(360, h))

    if auto:
        timer = ef.UITimer()
        timer.Interval = 1.0

        def tick(*_):
            timer.Stop()
            try:
                if auto.get("shot"):
                    _shot(dlg, auto["shot"])
                for key, v in auto.get("answers", {}).items():     # 欄の値を先に入れる（入れると「そのほか」が選ばれる）
                    if key in frees:
                        frees[key].Value = float(v)
                for key, v in auto.get("answers", {}).items():
                    if key in frees:
                        continue
                    if key == "_target":
                        if target is not None:
                            target.SelectedIndex = 0 if v == "update" else 1
                        continue
                    q = question(key)
                    radios[key].SelectedIndex = [x for x, _ in q["options"]].index(v)
                on_ok()
            except Exception:
                dlg.Close()
                raise

        timer.Elapsed += tick
        timer.Start()
    dlg.ShowModal()
    return result.get("answers") if result["ok"] else None


def _shot(dlg, path):
    """画面の写し（確かめ用）．"""
    import System.Drawing as sd
    s = dlg.Screen.LogicalPixelSize if dlg.Screen is not None else 1.0
    b = dlg.Bounds
    w, h = int(b.Width * s), int(b.Height * s)
    bmp = sd.Bitmap(w, h)
    g = sd.Graphics.FromImage(bmp)
    g.CopyFromScreen(int(b.X * s), int(b.Y * s), 0, 0, sd.Size(w, h))
    g.Dispose()
    bmp.Save(path)


# ---------------------------------------------------------------- 組み立て（Grasshopper の中）
NOTE_COLOR = (255, 255, 250, 205)
STEP_COLOR = (90, 150, 110, 200)
MODEL_COLOR = (90, 230, 160, 70)
COLORS_CUT, COLORS_SCORE = (255, 0, 0), (0, 0, 255)


def plugin_maker():
    """インストールした Kamikiri のコンポーネントを作る関数．"""
    import Grasshopper
    prox = {}
    for p in Grasshopper.Instances.ComponentServer.ObjectProxies:
        if p.Desc.Category == "Kamikiri":
            prox[p.Desc.Name] = p
    missing = [n for n in ("KK Board", "KK Joint", "KK Layout", "KK Export") if n not in prox]
    if missing:
        raise RuntimeError(T("Kamikiri のコンポーネント（{}）が見つからない．プラグインを入れ直して Rhino を再起動する", "Kamikiri components ({}) were not found. Reinstall the plugin and restart Rhino").format(
            T("，", ", ").join(missing)))
    return lambda name: prox[name].CreateInstance()


def _panel(doc, text, x, y, w, h, color=NOTE_COLOR):
    import System.Drawing as sd
    from Grasshopper.Kernel.Special import GH_Panel
    p = GH_Panel()
    p.CreateAttributes()
    p.UserText = text
    p.NickName = ""
    p.Properties.Colour = sd.Color.FromArgb(*color)
    try:
        p.Properties.Alignment = GH_Panel.Alignment.Left
    except Exception:
        pass
    p.Attributes.Pivot = sd.PointF(x, y)
    p.Attributes.Bounds = sd.RectangleF(x, y, w, h)
    doc.AddObject(p, False)
    return p


def _place(doc, obj, x, y):
    import System.Drawing as sd
    if obj.Attributes is None:
        obj.CreateAttributes()
    obj.Attributes.Pivot = sd.PointF(x, y)
    doc.AddObject(obj, False)
    obj.Attributes.ExpireLayout()
    obj.Attributes.PerformLayout()
    return obj


def _wire(src, out, dst, inp):
    s = [p for p in src.Params.Output if p.Name == out][0]
    [p for p in dst.Params.Input if p.Name == inp][0].AddSource(s)


def build(doc, x, y, ans, make=None):
    """答え ans で定義を組み立てる（(x, y) は左上）．作ったものを dict で返す．計算の後（予約した処理）で呼ぶ．"""
    from kamikiri import gh
    from Grasshopper.Kernel.Parameters import Param_Curve, Param_Geometry
    make = make or plugin_maker()
    s = settings(ans)
    b, j, lay = s["board"], s["joint"], s["layout"]
    out = {}
    yc = y + 80                     # コンポーネントの基準の高さ
    # 説明とモデルの入れ物
    out["summary"] = _panel(doc, "\n".join(summary(ans)), x, y - 200, 900, 150)
    howto = [T("① 「モデル」を右クリック → Set Multiple Geometries で，Rhino のモデル（面やソリッド）を選んで Enter", "1. Right-click 'Model' > Set Multiple Geometries, select the Rhino model (surfaces or solids) and press Enter"),
             T("　（モデルを入れるまでは，「モデル」が空なので橙色の警告が出る）", "   (Until you set the model, 'Model' is empty and shows an orange warning)")]
    if s["score"]:
        howto.append(T("② 「切り込み線」を右クリック → Set Multiple Curves で，板の表面に描いた線を選ぶ", "2. Right-click 'Score lines' > Set Multiple Curves and select the lines drawn on the board faces"))
    howto.append(T("{} 右端の DXF の run を True にすると書き出す", "{} Set run of the DXF component on the right to True to write the files").format(T("③", "3.") if s["score"] else T("②", "2.")))
    out["howto"] = _panel(doc, "\n".join(howto), x + 920, y - 200, 760, 150)
    model = Param_Geometry()
    model.NickName = T("モデル", "Model")
    out["model"] = _place(doc, model, x + 20, yc - 10)
    mem_model = [out["model"]]
    if s["score"]:
        sc = Param_Curve()
        sc.NickName = T("切り込み線", "Score lines")
        out["score"] = _place(doc, sc, x + 20, yc + 50)
        mem_model.append(out["score"])
    # コンポーネント
    out["board"] = _place(doc, make("KK Board"), x + 360, yc)
    out["joint"] = _place(doc, make("KK Joint"), x + 720, yc)
    out["layout"] = _place(doc, make("KK Layout"), x + 1080, yc)
    out["export"] = _place(doc, make("KK Export"), x + 1440, yc)
    _wire_param(out["model"], out["board"], "G")
    if s["score"]:
        _wire_param(out["score"], out["board"], "score")
    _wire(out["board"], "B", out["joint"], "B")
    _wire(out["joint"], "J", out["layout"], "B")
    _wire(out["layout"], "L", out["export"], "L")
    # 答えた値の部品
    w = {"board": [], "joint": [], "layout": [], "export": []}
    for key in ("t", "scale", "mode", "side"):
        if key in b:
            w["board"].append(gh.attach_left(doc, out["board"], key, gh.make_widget(key, b[key])))
    for key in ("rule", "cross", "tabs"):
        w["joint"].append(gh.attach_left(doc, out["joint"], key, gh.make_widget(key, j[key])))
    w["layout"].append(gh.attach_left(doc, out["layout"], "W", gh.make_slider("W", 50, 1500, lay["W"])))
    w["layout"].append(gh.attach_left(doc, out["layout"], "H", gh.make_slider("H", 50, 1500, lay["H"])))
    w["export"].append(gh.attach_left(doc, out["export"], "cutcol", gh.make_widget("cutcol", COLORS_CUT)))
    w["export"].append(gh.attach_left(doc, out["export"], "scorecol", gh.make_widget("scorecol", COLORS_SCORE)))
    w["export"].append(gh.attach_left(doc, out["export"], "run", gh.make_widget("run", False)))
    # 結果のまとめ
    res = _panel(doc, "", x + 1700, yc - 60, 360, 230, color=(245, 245, 245))
    res.AddSource([p for p in out["layout"].Params.Output if p.Name == "info"][0])
    res.AddSource([p for p in out["export"].Params.Output if p.Name == "info"][0])
    out["result"] = res
    # グループ（見出しは手順）
    out["groups"] = [
        gh.make_group(doc, mem_model, T("Rhino のモデル", "Rhino model"), MODEL_COLOR),
        gh.make_group(doc, [out["board"]] + w["board"], T("1 板にする", "1 Boards"), STEP_COLOR),
        gh.make_group(doc, [out["joint"]] + w["joint"], T("2 納まり", "2 Joints"), STEP_COLOR),
        gh.make_group(doc, [out["layout"]] + w["layout"], T("3 シートに並べる", "3 Sheet layout"), STEP_COLOR),
        gh.make_group(doc, [out["export"]] + w["export"] + [res], T("4 DXF に書き出す", "4 DXF export"), STEP_COLOR),
    ]
    out["widgets"] = w
    return out


def _wire_param(src, dst, inp):
    [p for p in dst.Params.Input if p.Name == inp][0].AddSource(src)


# ---------------------------------------------------------------- KK Start の中身
_seen = set()
_busy = set()
_last = {}          # コンポーネントごとの前回の答え（開き直したときの初期値）
_AUTO = None        # 確かめ用：ask の auto に渡す（置いてから組み上がるまでの流れを自動で通す）
_built = []         # 確かめ用：組み立てた結果
_errors = []        # 確かめ用：組み立てで起きた例外
_trace = []         # 確かめ用：計算と予約した処理の記録


def show(doc, out):
    """組み上がった定義が GH の画面に入るように，画面を動かす．"""
    try:
        import Grasshopper
        import System.Drawing as sd
        cv = Grasshopper.Instances.ActiveCanvas
        if cv is None or cv.Document is None or str(cv.Document.DocumentID) != str(doc.DocumentID):
            return
        objs = [v for k, v in out.items() if hasattr(v, "Attributes") and v.Attributes is not None]
        objs += [o for ws in out.get("widgets", {}).values() for o in ws]
        rs = [o.Attributes.Bounds for o in objs]
        x0, y0 = min(r.Left for r in rs), min(r.Top for r in rs)
        x1, y1 = max(r.Right for r in rs), max(r.Bottom for r in rs)
        z = min(1.0, cv.Width / (x1 - x0 + 120.0), cv.Height / (y1 - y0 + 120.0))
        cv.Viewport.Zoom = float(z)
        cv.Viewport.MidPoint = sd.PointF((x0 + x1) / 2.0, (y0 + y1) / 2.0)
        cv.Refresh()
    except Exception:
        pass


def _dialogs_allowed(doc):
    import os
    if os.environ.get("KAMIKIRI_NO_DIALOG"):
        return False
    try:
        import Grasshopper
        cv = Grasshopper.Instances.ActiveCanvas
        return cv is not None and cv.Document is not None and str(cv.Document.DocumentID) == str(doc.DocumentID)
    except Exception:
        return False


def next_position(doc, comp):
    """組み立てる位置：KK Start の右．2 回目からは，定義の下端より下．"""
    from kamikiri import gh
    gh._layout(comp)
    r = comp.Attributes.Bounds
    x, y = r.Right + 80, r.Top + 200
    others = [o for o in doc.Objects if o.InstanceGuid != comp.InstanceGuid and o.Attributes is not None
              and o.Attributes.Bounds.Left > r.Right]
    if others:
        y = max(y, max(o.Attributes.Bounds.Bottom for o in others) + 280)
    return x, y


# ---------------------------------------------------------------- 今ある定義の設定を読む・変える
def _recipients(comp, out, name):
    """comp の出力 out の先にある，名前 name のコンポーネント．"""
    res = []
    for p in comp.Params.Output:
        if p.Name != out:
            continue
        for r in p.Recipients:
            o = r.Attributes.GetTopLevel.DocObject
            if getattr(o, "Name", "") == name and o not in res:
                res.append(o)
    return res


def find_chains(doc):
    """定義の中の KK Board → KK Joint → KK Layout → KK Export のつながり（dict のリスト）．"""
    chains = []
    for o in doc.Objects:
        if getattr(o, "Name", "") != "KK Board":
            continue
        c = {"board": o}
        js = _recipients(o, "B", "KK Joint")
        c["joint"] = js[0] if js else None
        ls = _recipients(c["joint"], "J", "KK Layout") if c["joint"] is not None else _recipients(o, "B", "KK Layout")
        c["layout"] = ls[0] if ls else None
        es = _recipients(c["layout"], "L", "KK Export") if c["layout"] is not None else []
        c["export"] = es[0] if es else None
        chains.append(c)
    return chains


def nearest_chain(doc, comp):
    """KK Start にいちばん近いつながり（なければ None）．"""
    chains = find_chains(doc)
    if not chains:
        return None
    p = comp.Attributes.Pivot
    return min(chains, key=lambda c: (c["board"].Attributes.Pivot.X - p.X) ** 2 + (c["board"].Attributes.Pivot.Y - p.Y) ** 2)


def _param(comp, name):
    if comp is None:
        return None
    ps = [p for p in comp.Params.Input if p.Name == name]
    return ps[0] if ps else None


def _source(comp, name):
    p = _param(comp, name)
    if p is None or p.SourceCount == 0:
        return None
    return p.Sources[0].Attributes.GetTopLevel.DocObject


def read_value(comp, name):
    """入力 name の今の値（Value List，スライダー，Toggle，色見本，入力に直接入れた値）．分からなければ None．"""
    src = _source(comp, name)
    if src is not None:         # 型の名前はインタフェースの名前になることがあるので，持っている属性で見分ける
        if hasattr(src, "FirstSelectedItem"):
            it = src.FirstSelectedItem
            if it is None:
                return None
            e = str(it.Expression).strip()
            if e.startswith('"') and e.endswith('"'):
                return e[1:-1]
            try:
                return float(e)
            except ValueError:
                return e
        if hasattr(src, "Slider"):
            return float(str(src.Slider.Value))
        if hasattr(src, "SwatchColour"):
            c = src.SwatchColour
            return (c.R, c.G, c.B)
        if hasattr(src, "Value") and isinstance(src.Value, bool):
            return bool(src.Value)
        return None
    p = _param(comp, name)
    if p is not None and getattr(p, "PersistentDataCount", 0) > 0:
        from kamikiri import gh
        v = gh.unwrap(list(p.PersistentData.AllData(True))[0])
        return v
    return None


def read_answers(chain):
    """今ある定義の値を，アンケートの答えの形にする（答えにない値のところは既定のまま）．"""
    a = dict(defaults())
    b, j, lay, e = chain["board"], chain["joint"], chain["layout"], chain["export"]
    opts = lambda k: [v for v, _ in question(k)["options"]]
    v = read_value(b, "mode")
    if v in opts("model"):
        a["model"] = v
    v = read_value(b, "side")
    inv = {x: k for k, x in SIDE.items()}
    if v in inv:
        a["side"] = inv[v]
    v = read_value(b, "scale")
    if isinstance(v, (int, float)) and v > 0:
        k = "{:g}".format(v)
        if k in opts("scale"):
            a["scale"] = k
        else:
            a["scale"], a["scale_value"] = "custom", k
    v = read_value(b, "t")
    if isinstance(v, (int, float)) and "{:g}".format(v) in opts("t"):
        a["t"] = "{:g}".format(v)
    for k in ("rule", "cross"):
        v = read_value(j, k)
        if v in opts(k):
            a[k] = v
    v = read_value(j, "tabs")
    if isinstance(v, bool):
        a["tabs"] = "yes" if v else "no"
    Wv, Hv = read_value(lay, "W"), read_value(lay, "H")
    for k, (w, h) in SHEETS.items():
        if Wv == w and Hv == h:
            a["sheet"] = k
    p = _param(b, "score")
    a["score"] = "yes" if p is not None and p.SourceCount > 0 else "no"
    return a


def _set_value(doc, comp, name, value, make):
    """入力 name の部品の値を value にする．部品がなければ作ってつなぐ（コンポーネントのグループに入れる）．"""
    from kamikiri import gh
    import System
    import System.Drawing as sd
    if comp is None:
        return
    src = _source(comp, name)
    if src is None:
        p = _param(comp, name)
        if p is not None and getattr(p, "PersistentDataCount", 0) > 0:
            p.PersistentData.Clear()
        obj = gh.attach_left(doc, comp, name, make())
        for g in doc.Objects:          # コンポーネントのグループに入れる
            if hasattr(g, "ObjectIDs") and comp.InstanceGuid in list(g.ObjectIDs):
                g.AddObject(obj.InstanceGuid)
                g.ExpireCaches()
                break
        return
    if hasattr(src, "FirstSelectedItem"):
        items = list(src.ListItems)
        exprs = [str(it.Expression).strip() for it in items]
        if isinstance(value, str):
            want = '"{}"'.format(value)
            idx = exprs.index(want) if want in exprs else None
        else:
            idx = None
            for k, ex in enumerate(exprs):
                try:
                    if float(ex) == float(value):
                        idx = k
                except ValueError:
                    pass
        if idx is None:             # 一覧にない値は項目を足す
            from Grasshopper.Kernel.Special import GH_ValueListItem
            spec = gh.CHOICES.get(name, {})
            if isinstance(value, str):
                lab = value
            else:
                fmt = (spec.get("custom") or spec.get("label")) if isinstance(spec, dict) else None
                lab = (fmt or "{:g}").format(float(value))
            src.ListItems.Add(GH_ValueListItem(lab, '"{}"'.format(value) if isinstance(value, str)
                                                 else "{!r}".format(float(value))))
            idx = len(src.ListItems) - 1
        src.SelectItem(idx)
    elif hasattr(src, "Slider"):
        src.SetSliderValue(System.Decimal(float(value)))
    elif hasattr(src, "SwatchColour"):
        src.SwatchColour = sd.Color.FromArgb(255, *value)
    elif hasattr(src, "Value") and isinstance(src.Value, bool):
        src.Value = bool(value)
    else:
        return
    src.ExpireSolution(False)


def apply(doc, chain, ans):
    """今ある定義に答えを反映する．モデル，prio など答えにない入力はそのまま．"""
    from kamikiri import gh
    from Grasshopper.Kernel.Parameters import Param_Curve
    s = settings(ans)
    b, j, lay, e = chain["board"], chain["joint"], chain["layout"], chain["export"]
    bs = s["board"]
    for k in ("t", "scale", "mode"):
        _set_value(doc, b, k, bs[k], lambda k=k: gh.make_widget(k, bs[k]))
    if "side" in bs:
        _set_value(doc, b, "side", bs["side"], lambda: gh.make_widget("side", bs["side"]))
    for k in ("rule", "cross", "tabs"):
        _set_value(doc, j, k, s["joint"][k], lambda k=k: gh.make_widget(k, s["joint"][k]))
    for k in ("W", "H"):
        _set_value(doc, lay, k, s["layout"][k], lambda k=k: gh.make_slider(k, 50, 1500, s["layout"][k]))
    if e is not None:               # 色見本がなければ足す（あれば使い手の色のまま）
        for k, c in (("cutcol", COLORS_CUT), ("scorecol", COLORS_SCORE)):
            if _source(e, k) is None:
                _set_value(doc, e, k, c, lambda k=k, c=c: gh.make_widget(k, c))
    if s["score"] and b is not None and _param(b, "score").SourceCount == 0:     # 切り込み線の入れ物を足す
        sc = Param_Curve()
        sc.NickName = T("切り込み線", "Score lines")
        gh._layout(b)
        r = b.Attributes.Bounds
        _place(doc, sc, r.Left - 330, r.Bottom - 10)
        _param(b, "score").AddSource(sc)
    # 答えのまとめのパネルを直す
    for o in doc.Objects:
        if hasattr(o, "UserText") and str(o.UserText).startswith(SUMMARY_HEADS):
            o.UserText = "\n".join(summary(ans))
            o.ExpireSolution(False)
    for c in (b, j, lay, e):
        if c is not None:
            c.ExpireSolution(False)


def open_dialog(d, comp, first=False):
    """アンケートを開き，答えで定義を組み立てる（または今ある定義を変える）．計算の後（予約した処理）で呼ぶ．"""
    from kamikiri import gh
    key = str(comp.InstanceGuid)
    if first and _param(comp, "ask").SourceCount == 0:     # 開き直すためのボタン
        from Grasshopper.Kernel.Special import GH_ButtonObject
        btn = GH_ButtonObject()
        btn.CreateAttributes()
        btn.NickName = "ask"
        gh.attach_left(d, comp, "ask", btn)
    if not _dialogs_allowed(d) and _AUTO is None:
        return None
    chain = nearest_chain(d, comp)
    init = read_answers(chain) if chain is not None else _last.get(key)
    ans = ask(init, auto=_AUTO, existing=chain is not None)
    if ans is None:
        return None
    _last[key] = ans
    if chain is not None and ans.get("_target", "update") == "update":
        apply(d, chain, ans)
        _built.append((ans, dict(chain, updated=True)))
        return chain
    x, y = next_position(d, comp)
    out = build(d, x, y, ans)
    _built.append((ans, out))
    show(d, out)
    return out


def on_solve(ghenv, ask_value):
    """KK Start の計算のたびに呼ぶ．置いた直後か ask が True のとき，計算の後でアンケートを開く．"""
    import Grasshopper
    comp = ghenv.Component
    info = [T("質問に答えると，Kamikiri の定義を組み立てる．", "Answer the questions to build a Kamikiri definition."),
            T("ask のボタンを押すとアンケートを開き直す．今ある定義の設定を変えるか，もう一組組み立てるかを選べる．", "Press the ask button to reopen the questionnaire. You can change the existing definition or build another one.")]
    doc = comp.OnPingDocument() if hasattr(comp, "OnPingDocument") else None
    if doc is None:
        return info
    key = str(comp.InstanceGuid)
    p_ask = [p for p in comp.Params.Input if p.Name == "ask"][0]
    first = p_ask.SourceCount == 0 and key not in _seen
    _seen.add(key)
    _trace.append(("solve", key[:8], first, bool(ask_value), key in _busy))
    if not (first or ask_value) or key in _busy:
        return info

    def run(d):
        _trace.append(("run", key[:8], _dialogs_allowed(d)))
        try:
            if _dialogs_allowed(d):
                open_dialog(d, comp, first)
            elif first:                 # 確かめやビルドのとき：ボタンだけ付ける
                from kamikiri import gh
                from Grasshopper.Kernel.Special import GH_ButtonObject
                if p_ask.SourceCount == 0:
                    gh.attach_left(d, comp, "ask", GH_ButtonObject())
        except Exception as e:
            import Rhino
            import traceback
            _errors.append(traceback.format_exc())
            msg =T("Kamikiri：定義を組み立てられなかった（{}）．KK Start を置き直すか，ask のボタンでやり直す", "Kamikiri: could not build the definition ({}). Place KK Start again or retry with the ask button").format(e)
            Rhino.RhinoApp.WriteLine(msg)
            comp.AddRuntimeMessage(Grasshopper.Kernel.GH_RuntimeMessageLevel.Error, msg)
        finally:
            _busy.discard(key)

    _busy.add(key)
    doc.ScheduleSolution(10, Grasshopper.Kernel.GH_Document.GH_ScheduleDelegate(run))
    return info
