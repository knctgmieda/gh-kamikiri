"""事例（examples\\0N_*.gh）を作るときの共通の処理．インストールしたプラグインで組む．"""
import os


def clear_gh(log=None):
    """前に作った定義を GH の画面と DocumentServer から外す（そのプレビューが次の事例の画像に写らないように）．"""
    import Grasshopper
    canvas = Grasshopper.Instances.ActiveCanvas
    if canvas is not None:
        canvas.Document = None
    ds = Grasshopper.Instances.DocumentServer
    docs = [ds[i] for i in range(ds.DocumentCount)]
    for d in docs:
        try:
            d.Enabled = False
        except Exception:
            pass
        ds.RemoveDocument(d)
    if log:
        log("cleared GH documents:", len(docs))


def start(log, answers, x0=360.0, y0=560.0):
    """KK Start（ボタン付き）を置き，answers で定義を組む．(pf, cv, start, built, G, W) を返す．"""
    import ghtest
    from rhino_gh import Canvas
    from Grasshopper.Kernel.Special import GH_ButtonObject
    from kamikiri import gh as G, wizard as W      # 組み立ては src の版で行う（解くのはプラグインのコンポーネント）
    pf = ghtest.PluginFactory(log)
    if "KK Start" not in pf.proxies:
        raise RuntimeError("plugin (with KK Start) not loaded")
    cv = Canvas(pf)
    st = cv._place(pf.make("KK_Start"), 120, 60)    # ボタンがつながっているので，開いても勝手にアンケートは開かない
    G.attach_left(cv.doc, st, "ask", GH_ButtonObject())
    built = W.build(cv.doc, x0, y0, answers, make=lambda name: pf.make(name))
    return pf, cv, st, built, G, W


def fill(built, breps, curves=()):
    from Grasshopper.Kernel.Types import GH_Brep, GH_Curve
    for b in breps:
        built["model"].PersistentData.Append(GH_Brep(b))
    for c in curves:
        built["score"].PersistentData.Append(GH_Curve(c))


def row(built, label):
    return dict(board=built["board"], joint=built["joint"], layout=built["layout"], geo=built["model"], v={"label": label})


def bad_messages(msgs):
    return [x for x in msgs if "Error" in x or "Warning" in x]


def finish(root, cv, r, title, img, ghfile, log, tags=True):
    """解いて結果を集め，画像と .gh を保存する．(metrics, messages) を返す．"""
    import ghtest
    import samples as SM
    cv.solve()
    m = SM.metrics(cv, r)
    msgs = cv.messages()
    for x in msgs:
        log("  message:", x)
    log("board info:", m["binfo"])
    log("joint/layout info:", m["info"])
    SM.shot(os.path.join(root, "examples", "img", img), {"title": title, "tags": tags}, [r], [m], log)
    path = os.path.join(root, "examples", ghfile)
    log("saved:", path, cv.save(path))
    try:
        ghtest.canvas_shot(cv.doc, os.path.join(root, "build", "canvas_" + ghfile.replace(".gh", ".png")), log)
    except Exception as ex:
        log("canvas shot error:", ex)
    return m, msgs
