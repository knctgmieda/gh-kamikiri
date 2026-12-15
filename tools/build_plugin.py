"""Grasshopper のプラグイン（.gha）と Yak のパッケージ（.yak）を作る（Rhino の中で tools\\rhino_build.py から呼ぶ）．

Rhino 8 の Script Editor のプロジェクトの仕組み（RhinoCodePlatform.Projects）を，コードから使う．
  1. build\\Kamikiri.gh（コンポーネント 5 つ）をプロジェクトの Components に加える
  2. コンポーネントごとに名前，サブカテゴリ，説明を設定する
  3. build\\plugin\\Kamikiri.rhproj に保存し，build\\plugin\\rh8 にビルドする
Script Editor の UI で開けば，同じプロジェクトを手で直すこともできる．
"""
import glob
import json
import os
import re
import shutil

import clr

NAME = "Kamikiri"


def _version(root):
    src = open(os.path.join(root, "src", "kamikiri", "__init__.py"), encoding="utf-8").read()
    return re.search(r'__version__\s*=\s*"([^"]+)"', src).group(1)


def _png_bytes(bmp):
    import System
    import System.Drawing as sd
    ms = System.IO.MemoryStream()
    bmp.Save(ms, sd.Imaging.ImageFormat.Png)
    return ms.ToArray()


def _image_set(c):
    """components.json の 1 件から，プラグイン用のアイコンを作る（SVG と描いた画像．明るい画面と暗い画面で同じ絵）．"""
    import rhino_gh
    from Rhino.Runtime.Code.Display import Bitmap, ImageSet, Svg
    from RhinoCodePlatform.GH.Display import RenderedSet, ScriptImageSet
    svg = Svg(rhino_gh.icon_svg(c["file"], c["color"]))
    b = Bitmap(_png_bytes(rhino_gh.icon(c["file"], c["color"], 24)), 24)
    return ScriptImageSet(ImageSet(svg, svg), RenderedSet(b, b))


def build(root, log):
    import System
    from System.Reflection import BindingFlags as BF
    import rhino_gh
    rhino_gh.load_gh()
    clr.AddReference(r"C:\Program Files\Rhino 8\System\RhinoCodePlatform.Projects.dll")
    from Rhino.Runtime.Code import RhinoCode, ProgressReport
    from RhinoCodePlatform.Projects import Rhino3DComponentSource

    spec = json.load(open(os.path.join(root, "gh", "components.json"), encoding="utf-8"))
    gh = os.path.join(root, "build", "Kamikiri.gh")
    if not os.path.isfile(gh):
        raise RuntimeError("先に build\\Kamikiri.gh を作る（-Mode gh）")
    out = os.path.join(root, "build", "plugin")
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)

    RhinoCode.Languages.WaitStatusComplete()           # GH の定義を読む言語が読み込まれるのを待つ
    server = [s for s in RhinoCode.ProjectServers if "rhino3d" in str(s.Id).lower()][0]
    proj = server.CreateProject()
    ident = proj.Identity
    ident.Name = NAME
    ident.Description = ("Turn 3D models into laser-cut parts for styrene-board study models (boards, joints, layout, DXF) / "
                         "3D モデルをスチレンボード模型のレーザーカット用の部材に直す（板，納まり，配置，DXF）")
    ver = _version(root)
    # ProjectVersion(str) で作る．Parse（基底の PackageVersion）では patch が落ちて 0.1 になり，
    # ビルドのたびに patch が日数（0.1.9843 など）に置き換わる．patch は 0 にできない（Rhino の仕様）
    vt = ident.Version.GetType()
    ident.Version = System.Activator.CreateInstance(vt, System.Array[System.Object]([ver]))
    log("plugin identity:", ident.Name, ident.Version, "build", ident.Version.BuildVersion)

    cpath = proj.GetType().GetMethod("get_ComponentsPath", BF.Static | BF.NonPublic | BF.Public).Invoke(None, None)
    src = proj.Add(cpath, Rhino3DComponentSource(RhinoCode.CreateCode(System.Uri(gh))))
    comps = list(src.GetType().GetMethod("GetEditableComponents", BF.Instance | BF.NonPublic | BF.Public)
                 .Invoke(src, None))
    by_nick = {c["nick"]: c for c in spec["components"]}
    done = []
    for ec in comps:
        c = by_nick.get(ec.Nickname)
        if c is None:
            log("  unknown component in definition:", ec.Nickname)
            continue
        ec.Title = c["file"].replace("_", " ")
        ec.Nickname = c["nick"]
        ec.Description = c["desc"]
        ec.SubCategory = c["sub"]
        ec.Image = _image_set(c)        # アイコン（設定しないと既定の Python の絵になる）
        log("  icon", c["file"], "HasImage", ec.Image.HasImage, "Rendered", ec.Image.Rendered.HasImage)
        ec.OnEdited()                   # 設定をコンポーネントソース（GH の定義）に書き戻す
        done.append((ec.Title, ec.SubCategory, str(ec.Id)))
    log("plugin components:", done)

    from Rhino.Runtime.Code.Storage.Local import FileStorage
    rhproj = os.path.join(out, NAME + ".rhproj")
    proj.Store(FileStorage(System.Uri(rhproj)))
    proj.Settings.BuildPath = System.Uri(out + os.sep)

    msgs = []

    class Progress(System.IProgress[ProgressReport]):
        __namespace__ = "KamikiriBuild"

        def Report(self, value):
            msgs.append(str(getattr(value, "Message", value)))

    proj.Build(proj.Host, proj.Settings.BuildTarget, Progress())
    log("plugin build:", " / ".join(msgs))
    gha = glob.glob(os.path.join(out, "**", "*.gha"), recursive=True)
    yak = glob.glob(os.path.join(out, "**", "*.yak"), recursive=True)
    log("plugin files:", [os.path.relpath(p, root) for p in gha + yak])

    # 生成されたコードで，コンポーネントの ID とサブカテゴリを確かめる
    cs = "".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(out, "**", "ProjectComponent_*.cs"),
                                                                    recursive=True))
    ok = len(gha) == 1 and len(yak) == 1
    icons = set(re.findall(r's_scriptIconData = "([^"]*)"', cs))
    ok_icon = len(icons) == len(spec["components"])         # コンポーネントごとに違う絵が入っている
    log("  check icons: {} different images ->".format(len(icons)), "OK" if ok_icon else "NG")
    ok &= ok_icon
    for c in spec["components"]:
        gid = str(rhino_gh.component_guid(c))
        has = gid in cs and 'subCategory: "{}"'.format(c["sub"]) in cs and 'category: "{}"'.format(NAME) in cs
        log("  check", c["file"], gid, "->", "OK" if has else "NG")
        ok &= has
    return ok
