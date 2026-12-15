# gh-kamikiri

**Kamikiri**（カミキリ）は，Grasshopper（Rhino 8）で建築の 3D モデルをスチレンボード模型のレーザーカット用の平面の部材に直すプラグインである．コンペや設計製図の模型づくりに使う．名前はカミキリムシと「紙切り」にかけている．

```
3D モデル ─ KK Board ─ KK Joint ─ KK Layout ─ KK Export ─ DXF
            板にする    納まり      シートに並べる  書き出す
```

MIT ライセンス（[LICENSE](LICENSE)）．作者 Genki MIEDA．

画面（アンケート，メッセージ，info）は，Rhino を日本語で使っていれば日本語，それ以外は英語になる．コンポーネントと入出力の説明は英語と日本語を併記している．

## English

**Kamikiri** is a Grasshopper plugin for Rhino 8 (Windows) that turns architectural 3D models into flat laser-cut parts for styrene-board (foam board) study models.

- **KK Start**: answer a questionnaire and the whole definition is built for you. Start here.
- **KK Board**: turns surfaces, solid boxes or building masses into boards of the given thickness and scale.
- **KK Joint**: resolves where boards meet (butt joints, half-laps at crossings, optional tabs).
- **KK Layout**: nests the parts on sheets (one set of sheets per thickness).
- **KK Export**: writes one DXF per sheet, with cut lines (layer CUT) and score lines (layer SCORE) in separate colours.

The user interface is in English, or in Japanese when Rhino runs in Japanese. Install: download `Kamikiri.Components.gha` from food4Rhino, unblock it (right-click > Properties > Unblock), put it in Grasshopper's Components Folder (File > Special Folders > Components Folder) and restart Rhino. Example files are in `examples/` (their notes are in Japanese).

## インストール

Rhino 8 が要る（Windows）．次のどちらかで入れる．

- **パッケージ（.yak）**：Rhino のコマンドラインで `_-PackageManager _Install "（.yak のパス）"` を実行し，Rhino を再起動する．アンインストールは `PackageManager` の画面の「Installed」から行う．
- **プラグイン（.gha）**：Grasshopper の File > Special Folders > Components Folder を開き，`Kamikiri.Components.gha` を置く．ファイルのプロパティで「ブロックの解除」をしてから Rhino を再起動する．

Grasshopper の上部に **Kamikiri** のタブができ，次の 5 つが並ぶ．

| パネル | コンポーネント | 働き |
|---|---|---|
| 0 Start | KK Start | アンケートに答えると，下の 4 つをつないだ定義を組み立てる（初めての人はここから） |
| 1 Model | KK Board | 3D モデルを板にする |
| 1 Model | KK Joint | 板どうしの納まり（突き付け，相欠き，ほぞ） |
| 2 Fabricate | KK Layout | シートに並べる |
| 2 Fabricate | KK Export | DXF に書き出す |

使い方の例は `examples\` にある．`00_house.gh` は一連の流れ（小さな家，1/100，板厚 2 mm），`01_wood2f.gh`〜`03_multi_t.gh` は事例（2 階建ての軸組木造 1/50，山とビル群のある敷地模型 1/1000，複数の厚さのスチレンボード），`Kamikiri_samples.gh` は 9 つのパラメータについて値だけを変えた例を並べたもの（1 パラメータが 1 つのグループ）で，違いを見比べられる（一覧と画像は [examples/README.md](examples/README.md)）．

KK Board を置くと `t` に板厚の Value List が，KK Export を置くと `cutcol`，`scorecol` に線の色の Colour Swatch（赤，青）と，`run` に Boolean Toggle が自動でつながる．DXF の線の色は Colour Swatch の色を変えれば変わる．これらはコンポーネントと一緒にグループにまとまるので，グループの背景をドラッグすれば一緒に動く．ほかの入力は，つながなければ既定値で動く．

## はじめに：KK Start

初めて使うときは，タブの左端の **KK Start** を置く．アンケートの画面が開くので，質問に答えて「組み立てる」を押すと，KK Board → KK Joint → KK Layout → KK Export がつながり，答えた値の Value List やスライダーが付いた定義が組み上がる．

| 質問 | 決まる入力 |
|---|---|
| Rhino のモデルはどう描いたか（面／厚みのある直方体／建物の外形の塊／混在） | `mode` |
| 面は壁のどこを描いたか（壁の中心／外側の面／内側の面．面で描いたときだけ） | `side` |
| 何分の 1 の模型をつくるか（1/50，1/100，1/200，1/300，模型の寸法，そのほか：欄に 1/○ の○を入れる） | `scale` |
| スチレンボードの厚さ | `t` |
| 壁と床（屋根）が突き当たるところは，どちらを端まで通すか | `rule` |
| 壁どうしが十字に交わるところはどう組むか | `cross` |
| 板の端に凸凹（ほぞ）を付けるか | `tabs` |
| 加工機に入れるスチレンボードの大きさ（A2，A3，A4，B2） | `W`，`H` |
| 切り込み線を使うか | `score` の入力（曲線のパラメータ）を置くか |

組み上がったら，「モデル」のパラメータを右クリックして Set Multiple Geometries で Rhino のモデルを選び，KK Export の `run` を True にすれば DXF ができる．手順は定義の上のパネルにも書いてある．答えを変えたいときは，KK Start の左のボタン（`ask`）を押す．定義がすでにあれば，アンケートは今の値を初期値にして開き，「今ある定義の設定を変える」（モデルや `prio` など答えにない入力はそのまま，答えた値の部品だけを直す）か「新しい定義をもう一組，下に組み立てる」かを選べる．新しく組んだ定義は，モデルを入れるまで「モデル」が空なので橙色の警告が出る．聞かない入力（`tw`，`tn`，`clr`，`prio`，`margin`，`gap`，`rot` など）は既定値のままなので，必要になったら自分でつなぐ．

## 使い方

KK Start を使わずに自分で組むときは次のとおり．

1. Rhino のモデルを Brep のパラメータ（または Geometry）に取り込み，KK Board の `G` につなぐ．
2. 実寸（mm）で描いたモデルは `scale` に縮尺の分母を入れる（1/100 なら 100）．
3. `t` は板厚（模型の寸法，mm）．置くと，市販の厚さ（1，2，3，5，7 mm）の Value List が付く．
   `G` の入力ごとに違う板厚にするなら，`t` に `G` と同じ順の数のリストをつなぐ（足りない分は最後の値）．例：壁は 3 mm，床は 5 mm．
4. KK Joint で納まりを決める．`tabs` を True にするとほぞが付く．
5. KK Layout にシートの寸法（`W`，`H`）を入れる．板厚が違う板は別のシートになる．
6. KK Export の `run` を True にすると DXF ができる．ファイル名に板厚が入る（例 `kamikiri_02_t3mm.dxf`）．加工機のソフトでは単位を mm として読み込む．

### 切り込み線と色

- 目地や窓枠の表現など，貫通させずに浅く彫る線は，KK Board の `score` に曲線をつなぐ．曲線は 3D の板の表面（または面で描いたなら面の上）に描く．
  - どの板の上の線かは自動で見分ける．どの板にも載っていない線は警告が出る．
  - レーザーは上から彫るので，線を描いた面が上になるよう部材を裏返して並べる（鏡像にはならない）．
  - 納まりで欠き取られた部分や，窓・ほぞ穴の上の部分は除く．
- DXF のレイヤと色

  | 線 | レイヤ | 色の入力 | 既定の色 |
  |---|---|---|---|
  | 切断線（部材の外形と穴） | CUT | `cutcol` | 赤（色番号 1） |
  | 切り込み線 | SCORE | `scorecol` | 青（色番号 5） |
  | シートの外枠（`frame` が True のとき） | SHEET | — | 灰（色番号 8） |

  色は DXF の色番号（ACI）のいちばん近い色にして，レイヤと図形の両方に書く．赤・黄・緑・水色・青・マゼンタ・黒はそのまま伝わる．加工機のソフトでは，色ごとに切断と浅彫りの条件（出力，速度）を割り当てる．

### 板厚の効き方

板厚は次のすべてに効く．板厚を変えれば，部材の形がそれに合わせて変わる．

- 突き付けで欠き取る長さ（相手の板の厚さ分）
- 面やボリュームの角をふさぐために広げる量（相手の板の厚さの半分または全部）
- 相欠きの溝の幅とほぞ穴の幅（相手の板の厚さ＋すき間）
- ほぞの幅の既定（接する 2 枚の厚い方の 2.5 倍，最小 3 mm）
- 配置のシート（板厚ごとに別）

### 入力のモデル

| 種類 | 例 | 板厚の付き方 |
|---|---|---|
| 面（surface） | 壁や床を 1 枚ずつの平面で描いたモデル | `side`：center（面が板の中心），front（法線の側），back（反対側） |
| 板厚つきのソリッド（solid） | 壁や床を板の厚さの直方体で描いたモデル | ソリッドそのものの厚さ（`t` は使わない） |
| 閉じたボリューム（volume） | 建物の外形を 1 つの塊で描いたモデル | 外皮の各面の内側 |

`mode` が auto なら入力ごとに自動で見分ける．閉じた立体のうち，向かい合う平行な 2 面の間隔が面の寸法の 1/4 以下の柱状のものを板とみなし，それ以外をボリュームとみなす．

面とボリュームでは，板厚を付けたときに角が欠けないよう，接する辺の分だけ板を広げる（出隅のボリュームは広げない，入隅は板厚分，面の中心に付けたときは板厚の半分）．曲面は板にできないので除く．

### 納まり（KK Joint）

- 突き付け：重なる 2 枚のうち，優先度の高い板を残し，低い板から重なりを除く．
  - `rule`：floor（水平の板が勝つ），wall（鉛直の板が勝つ），order（入力の順），area（大きい板）．
  - 同じ優先度なら面積の大きい板が勝つ．`prio` に板ごとの数を入れると，それが最優先になる．
- 十字の交差（`cross`）：split（負ける板を 2 枚に分ける）か halve（相欠き．負ける板は上から，勝つ板は下から欠く）．
- ほぞ（`tabs`）：突き付けの接合に，幅 `tw` のほぞと貫通のほぞ穴を付ける．`tw` を省けば板厚から決める．すき間は `clr`．数は `tn`（0 なら長さ 4×`tw` に 1 個）．

板の名前（`tag`）は 3D と配置の両方に出るので，組み立てのときの照合に使う．

### 限界

- 直角でない角は，小さな出っ張りやすき間が残る．ほぞは直交する接合にだけ付ける．斜めに欠かれた板は，板厚の全体がそろう部分だけを切り出す．レーザーの切り幅より細い重なり（平均の断面が 0.1 mm 角未満）が残ったときは，警告でなく注記を出す．
- 配置は部材の外接長方形で行う（形に沿った詰め込みはしない）．
- 部材番号の刻印と，レーザーの切り幅の補正はしない．

## 開発

コードは `src/kamikiri`，GH のコンポーネントのラッパは `gh/KK_*.py`，入出力とサブカテゴリの定義は `gh/components.json` にある．

ビルドの流れは次のとおり．

1. ラッパの `kamikiri import` の区画を `src/kamikiri` の全体に置き換えた Script コンポーネントを並べて，`build\Kamikiri.gh` を作る．
2. それを Rhino 8 の Script Editor のプロジェクト（`build\plugin\Kamikiri.rhproj`）に加える．
3. プラグイン `build\plugin\rh8\Kamikiri.Components.gha` と Yak のパッケージ `build\plugin\rh8\kamikiri-*.yak` を作る．

コンポーネントの ID はファイル名から決まる固定の値（`tools\rhino_gh.py` の `component_guid`）で，版を上げても変わらない．

### 確認

```powershell
$py = "$env:USERPROFILE\.rhinocode\py39-rh8\python.exe"
& $py tests\test_core.py                                                  # 配置と DXF（Rhino 不要）
powershell -ExecutionPolicy Bypass -File tools\build_gh.ps1 -Mode all     # Rhino を起動する
```

`build_gh.ps1` は Rhino を起動して次を行い，`build\rhino_build.log` に結果を書く．

- `test`：幾何の自己診断．板の体積の合計が理論の体積（箱の殻など）と一致すること，重なりが残らないこと，寸法，板厚の違う板，配置，DXF．
- `gh`：`build\Kamikiri.gh`（Script コンポーネント 5 つ）を作る．
- `ghtest`：本物の GH の上で，Script 版で例の定義を組み立てて解く（`build\Kamikiri_example_script.gh`，確認用の画像 `build\preview_*.png`）．KK Start のアンケートの画面を開いて自動で答え（画面の写しは `build\preview_wizard*.png`），その答えで組み立てた定義を解いて，値と結果を確かめる（`build\Kamikiri_start*.gh`，`build\preview_start*.png`）．さらに，GH の画面に出した定義に KK Start を置くところから，アンケートが自動で開き，答えた値（板厚 3 mm，A4）で組み上がるまでの実際の流れを通す（`build\preview_wizard_flow*.png`，`build\preview_flow*.png`）．
- `plugin`：プラグインと Yak のパッケージを作る．
- `plugintest`：プラグイン版で例の定義を組み立てて解く．配る例 `build\Kamikiri_example.gh` と，GH の画面の写し `build\preview_canvas.png` はこのとき保存する．
  - Kamikiri がパッケージで入っている PC では，そのパッケージを今回のビルドに入れ替えてから確かめる（古い版のフォルダは消す）．
  - 入っていない PC では，Grasshopper の Libraries に一時的にプラグインを置いて確かめ，終われば消す．
- アイコンの見本（実寸と 4 倍）は `gh` のときに `build\icons_preview.png` に書く．

`-Mode all` は `test`，`gh`，`ghtest`，`plugin` を行い，続けて Rhino を起動し直して `plugintest` を行う．

`-Mode examples` は，インストールしたプラグインで事例（`examples\01_wood2f.gh`，`02_site.gh`，`03_multi_t.gh` と `img\` の画像）を作り直す．部材の数，警告が出ないこと，板厚ごとのシートなどを確かめる．1 つだけなら `-Mode wood`，`site`，`multit`．

`-Mode samples` は，インストールしたプラグインで `examples\` のサンプル（`Kamikiri_samples.gh` と `img\` の画像）を作り直す．例ごとに寸法，板の数，ほぞの数などを確かめ，結果を `build\rhino_build.log` に書く．GH の画面の写しは `build\canvas_*.png` に保存する．
