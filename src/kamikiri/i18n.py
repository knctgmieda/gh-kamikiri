"""画面の言語（日本語か英語）．Rhino を日本語で使っていれば日本語，それ以外は英語．

環境変数 KAMIKIRI_LANG（ja / en）があればそれを優先する（確かめ用）．
Rhino の外（test_core など）では，KAMIKIRI_LANG がなければ日本語．
"""
import os

_lang = None


def lang():
    global _lang
    if _lang is None:
        v = (os.environ.get("KAMIKIRI_LANG") or "").strip().lower()
        if v not in ("ja", "en"):
            try:
                import Rhino
                v = "ja" if int(Rhino.ApplicationSettings.AppearanceSettings.LanguageIdentifier) == 1041 else "en"
            except Exception:
                v = "ja"
        _lang = v
    return _lang


def set_lang(v):
    """言語を切り替える（確かめ用．None で決め直す）．"""
    global _lang
    _lang = v


def T(ja, en):
    """日本語と英語の組から，今の言語のほうを返す．"""
    return ja if lang() == "ja" else en
