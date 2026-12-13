#!/bin/bash
cd -- "$(dirname -- "$0")" || exit 1
if ! python3 -c 'import sys; raise SystemExit(sys.version_info < (3, 9))' 2>/dev/null || ! python3 -m vibe_quant ui; then
    printf '%s\n' '启动失败。请使用 Python 3.9 或更新版本，并查看本窗口中的错误。' >&2
    exit 1
fi
