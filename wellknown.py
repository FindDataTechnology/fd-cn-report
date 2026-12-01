"""线自描述端点 `/.well-known/line-manifest.json`——薄适配层。

实现与安全面（候选路径链、404/500 区分、缓存头、路由挂载）在
`fd_open_data_protocol.line_ops.wellknown`；本模块只把锚点钉在本仓
（`__file__`），并保留本地调用方与测试用到的模块级名字与返回形状。
"""

from __future__ import annotations

from pathlib import Path

from fd_open_data_protocol.line_ops import wellknown as _shared

WELL_KNOWN_PATH = _shared.WELL_KNOWN_PATH
ENV_MANIFEST_PATH = _shared.LINE_MANIFEST_ENV
CACHE_CONTROL = _shared.MANIFEST_CACHE_CONTROL

def _anchor() -> Path:
    # 运行期读模块的 __file__（测试会 monkeypatch 它来模拟 site-packages 布局）
    return Path(__file__).resolve()


def manifest_candidates() -> list[Path]:
    return _shared.manifest_candidates(_anchor())


def manifest_path() -> Path:
    return _shared.manifest_path(_anchor())


def manifest_response() -> tuple[int, bytes, dict[str, str]]:
    status, body, extra = _shared.manifest_response(_anchor())
    headers = {k.decode(): v.decode() for k, v in extra if k.lower() != b"content-type"}
    return status, body, headers


def register(mcp) -> None:
    _shared.register(mcp, anchor=_anchor())
