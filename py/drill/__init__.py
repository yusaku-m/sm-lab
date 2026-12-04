"""一問一答（次回の再テストに向けた個人別の復習）。

標準ライブラリだけで書き、sm-lab の公開ページ（`drill/`）でも Pyodide で同じコードを動かす
（`python -m packages.drill.sync_sm_lab` で写す）。続きは `3-4ME_Quiz_Commons/一問一答バックログ.md`。
"""
from . import bank, skills  # noqa: F401  （問題の登録）
from .core import REGISTRY, Drill, Result  # noqa: F401
from .session import Session  # noqa: F401
