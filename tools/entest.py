"""英語の画面の確かめ（food4rhino は英語を求める）．build_gh.ps1 -Mode entest -Lang en で動かす．

インストールしたプラグインで，KK Start のアンケートと，答えから組み立てた定義を英語で出し，
メッセージ，info，パネル，グループの見出し，部品の名前に日本語が残っていないことを確かめる．
わざと使えない形状（曲線）を入れて，警告も英語で出ることを見る．画面は画像に写す．
"""
import os
import re

import Rhino.Geometry as rg

JP = re.compile(r"[぀-ヿ一-鿿！-～]")


def run(root, log):
    import sys
    import ghtest
    from rhino_gh import Canvas
    from Grasshopper.Kernel.Types import GH_Brep, GH_Curve
    log("KAMIKIRI_LANG:", os.environ.get("KAMIKIRI_LANG"))
    # ほかの PC と同じ条件にする：手元の src を読めないようにし，読み込み済みの kamikiri を捨てる
    src = os.path.normcase(os.path.abspath(os.path.join(root, "src")))
    sys.path[:] = [p for p in sys.path if os.path.normcase(os.path.abspath(p)) != src]
    for k in [k for k in sys.modules if k == "kamikiri" or k.startswith("kamikiri.")]:
        del sys.modules[k]
    pf = ghtest.PluginFactory(log)
    if len(pf.proxies) != len(ghtest.cv_spec(root)):
        log("plugin not loaded: found", list(pf.proxies))
        return False
    cv = Canvas(pf)
    start = cv.sb("KK_Start", 60, 100)          # プラグインの kamikiri（埋め込み版）を読み込ませる
    cv.solve()
    W, G = sys.modules["kamikiri.wizard"], sys.modules["kamikiri.gh"]
    I = sys.modules["kamikiri.i18n"]
    log("kamikiri in use:", getattr(sys.modules["kamikiri"], "__embed_key__", "src"), "lang:", I.lang())
    files = {k: getattr(m, "__file__", "") for k, m in sys.modules.items() if k == "kamikiri" or k.startswith("kamikiri.")}
    not_embedded = [k for k, f in files.items() if not str(f).startswith("<kamikiri embedded>")]
    log("kamikiri modules:", sorted(files), "not embedded:", not_embedded)
    if not_embedded:
        return False
    texts = []                                  # 確かめる文

    ans = dict(ghtest.WIZ_ANSWERS)
    got = W.ask(auto={"answers": ans, "shot": os.path.join(root, "build", "preview_wizard_en.png")})
    texts += [q["q"] for q in W.QUESTIONS] + [t for q in W.QUESTIONS for _, t in q["options"]] + \
        [q.get("hint", "") for q in W.QUESTIONS]
    built = W.build(cv.doc, 300, 360, ans, make=lambda name: pf.make(name.replace(" ", "_")))
    for b in ghtest.house():
        built["model"].PersistentData.Append(GH_Brep(b))
    built["model"].PersistentData.Append(GH_Curve(rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1000))))  # 使えない形状
    for c in ghtest.score_lines():
        built["score"].PersistentData.Append(GH_Curve(c))
    cv.solve()
    infos = []
    for k in ("board", "joint", "layout", "export"):
        v = [str(G.unwrap(g)) for g in cv.out(built[k], "info")]
        log("info", k, v)
        infos += v
    msgs = cv.messages()
    for m in msgs:
        log("  message:", m)
    panels = [str(o.UserText) for o in cv.doc.Objects if hasattr(o, "UserText")]
    names = [str(o.NickName) for o in cv.doc.Objects]
    for p in panels:
        log("panel:", p.replace("\n", " | "))
    log("names:", names)
    texts += infos + msgs + panels + names
    jp = [t for t in texts if JP.search(t)]
    for t in jp:
        log("  JAPANESE:", t)
    ok_msgs = any("Curves are not supported" in m for m in msgs)
    ok_info = any("board(s)" in x for x in infos) and any("sheet(s)" in x for x in infos)
    log("english: dialog {} warning {} info {} japanese left {}".format(got == ans, ok_msgs, ok_info, len(jp)))
    try:
        ghtest.canvas_shot(cv.doc, os.path.join(root, "build", "preview_canvas_en.png"), log)
    except Exception as ex:
        log("canvas shot error:", ex)
    return got == ans and ok_msgs and ok_info and not jp
