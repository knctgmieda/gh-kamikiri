#! python3
"""Rhino の中で実行する．tools\\build_gh.ps1 から起動する．

  test   ：幾何の自己診断（体積の保存，重なりのないこと，寸法，配置，DXF）
  gh     ：gh\\components.json から，ライブラリを埋め込んだコンポーネントを並べた build\\Kamikiri.gh を作る
  ghtest ：本物の GH の上で例の定義を組み立てて解き，build\\Kamikiri_example.gh に保存する

経過は build\\rhino_build.log に書く．最後の行が DONE なら終了．
"""
import os
import sys
import tempfile
import time
import traceback

import Rhino
import Rhino.Geometry as rg

ROOT = os.environ.get("KAMIKIRI_ROOT") or os.path.join(os.path.expanduser("~"), "projects", "gh-kamikiri")
BUILD = os.path.join(ROOT, "build")
os.makedirs(BUILD, exist_ok=True)
LOG = os.path.join(BUILD, "rhino_build.log")
MODE = os.environ.get("KAMIKIRI_BUILD_MODE", "all")
os.environ["KAMIKIRI_NO_DIALOG"] = "1"      # KK Start のアンケートを勝手に開かない（確かめでは直接呼ぶ）
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

_log = open(LOG, "w", encoding="utf-8")


def log(*a):
    _log.write(" ".join(str(x) for x in a) + "\n")
    _log.flush()


def run_selftest():
    import selftest
    return selftest.run(log)


def build_gh():
    from rhino_gh import Factory, Canvas
    f = Factory(ROOT, log)
    cv = Canvas(f)
    for k, c in enumerate(f.spec["components"]):
        comp = f.make(c["file"])
        cv._place(comp, 100 + 300 * k, 100)
        log("component", c["file"], "in:", [p.Name for p in comp.Params.Input], "out:", [p.Name for p in comp.Params.Output])
    path = os.path.join(BUILD, "Kamikiri.gh")
    ok = cv.save(path)
    log("saved:", path, ok)
    from rhino_gh import icon_preview
    log("icon preview:", icon_preview(f.spec, os.path.join(BUILD, "icons_preview.png")))
    return ok


def ghtest():
    _paths()
    import ghtest as G
    return G.run(ROOT, log)


def _paths():
    """GH の Script コンポーネントを動かすと sys.path が戻されるので，tools と src を入れ直す．"""
    for p in (os.path.join(ROOT, "src"), os.path.join(ROOT, "tools")):
        if p not in sys.path:
            sys.path.insert(0, p)


def plugin():
    _paths()
    import build_plugin as P
    return P.build(ROOT, log)


def pkginstall():
    """build\\plugin の .yak を PackageManager でインストールする（入っている版を置き換える）．"""
    import glob
    yak = glob.glob(os.path.join(BUILD, "plugin", "**", "*.yak"), recursive=True)[0]
    ok = Rhino.RhinoApp.RunScript('_-PackageManager _Install "{}" _Enter'.format(yak), False)
    pk = os.path.join(os.environ["APPDATA"], "McNeel", "Rhinoceros", "packages", "8.0", "Kamikiri")
    log("package install:", os.path.basename(yak), ok, "->", os.listdir(pk) if os.path.isdir(pk) else None)
    return ok


def plugintest():
    import ghtest as G
    return G.run(ROOT, log, use_plugin=True)


def entest():
    """英語の画面（-Lang en で起動する）．インストールしたプラグインで確かめる．"""
    _paths()
    import entest as E
    return E.run(ROOT, log)


def samples():
    """パラメータの違いを見比べるサンプル（examples\\）．インストールしたプラグインで組む．"""
    _paths()
    import samples as S
    return S.run(ROOT, log)


def wood():
    """事例：2 階建ての軸組木造（examples\\01_wood2f.gh）．インストールしたプラグインで組む．"""
    _paths()
    import example_wood as E
    return E.run(ROOT, log)


def site():
    """事例：山とビル群のある敷地模型（examples\\02_site.gh）．"""
    _paths()
    import example_site as E
    return E.run(ROOT, log)


def multit():
    """事例：複数の厚さのスチレンボード（examples\\03_multi_t.gh）．"""
    _paths()
    import example_multit as E
    return E.run(ROOT, log)


def examples():
    """事例をすべて作り直す．"""
    ok = True
    for name, fn in (("wood", wood), ("site", site), ("multit", multit)):
        try:
            _paths()
            import example_common
            example_common.clear_gh(log)     # 前の事例のプレビューが画像に写らないように
            r = bool(fn())
        except Exception:
            log("[{}] error:\n{}".format(name, traceback.format_exc()))
            r = False
        log("[{}] {}".format(name, "OK" if r else "NG"))
        ok &= r
    return ok


try:
    ok = True
    t0 = time.time()
    log("Rhino", Rhino.RhinoApp.Version, "Python", sys.version.split()[0])
    if MODE.startswith("script:"):      # 調べもの用：任意のスクリプトを実行する（run(log) を呼ぶ）
        import importlib.util
        spec = importlib.util.spec_from_file_location("probe", MODE[7:])
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        try:
            ok &= bool(mod.run(log))
        except Exception:
            log("script error:\n" + traceback.format_exc())
            ok = False
    for mode, fn in (("test", run_selftest), ("gh", build_gh), ("ghtest", ghtest), ("plugin", plugin),
                     ("pkginstall", pkginstall), ("plugintest", plugintest), ("entest", entest),
                     ("samples", samples), ("wood", wood),
                     ("site", site), ("multit", multit), ("examples", examples)):
        if MODE == mode or (MODE == "all" and mode in ("test", "gh", "ghtest", "plugin")):
            try:
                r = bool(fn())
                log("[{}] {}".format(mode, "OK" if r else "NG"))
                ok &= r
            except Exception:
                log("[{}] error:\n{}".format(mode, traceback.format_exc()))
                ok = False
    log("time {:.1f} s".format(time.time() - t0))
    log("RESULT", "OK" if ok else "NG")
finally:
    log("DONE")
    _log.close()
