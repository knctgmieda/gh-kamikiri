"""スチレンボード模型のレーザーカット用に，3D モデルを平面の部材に直す．

モジュール
  nest  シートへの配置（Rhino に依存しない）
  dxf   DXF の書き出しと読み込み（Rhino に依存しない）
  geom  板の取り出しと納まり（Rhino の中で使う）
  sheet 配置と書き出しの Rhino 側の処理（Rhino の中で使う）
  gh    Grasshopper の受け渡し（Rhino の中で使う）
"""
__version__ = "0.1.2"   # Rhino のプロジェクトは patch を 0 にできないので 0.1.1 から始める
