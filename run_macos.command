#!/bin/bash
set -euo pipefail
cd -- "$(dirname "$0")"

fail() { printf '\n%s\n' "$1" >&2; read -r -p 'Press Return to close / 回车关闭：' _ || true; exit 1; }
[ "$(uname -s)" = Darwin ] || fail 'This launcher requires macOS / 此启动器仅适用于 macOS。'
command -v python3.12 >/dev/null 2>&1 || fail 'Install the Apple Silicon / universal2 Python 3.12 from python.org first / 请先安装 python.org 的 Python 3.12。'
python3.12 tools/macos_preflight.py || fail 'Use native ARM64 Python on macOS 14+; do not run Python under Rosetta / 需要 macOS 14+ 和原生 ARM64 Python，请勿使用 Rosetta Python。'
venv_path="$PWD/.venv-macos-arm64"
if [ ! -x "$venv_path/bin/python" ]; then
    python3.12 -m venv "$venv_path" || fail 'Could not create the local Python environment / 无法创建本地运行环境。'
fi
"$venv_path/bin/python" tools/macos_preflight.py || fail 'Existing environment has an incompatible architecture / 已有环境架构不匹配。'
requirements_hash="$("$venv_path/bin/python" -c 'import hashlib;from pathlib import Path;print(hashlib.sha256(Path("requirements-macos.txt").read_bytes()).hexdigest())')"
installed_hash=''
[ ! -f "$venv_path/.requirements-sha256" ] || installed_hash="$(cat "$venv_path/.requirements-sha256")"
if [ "$installed_hash" != "$requirements_hash" ]; then
    printf 'First setup downloads runtime dependencies / 首次启动将联网安装运行依赖。\n'
    "$venv_path/bin/python" -m pip install --only-binary=:all: -r requirements-macos.txt || fail 'Dependency installation failed; see the error above / 依赖安装失败，请查看上方错误。'
    printf '%s\n' "$requirements_hash" > "$venv_path/.requirements-sha256"
fi
"$venv_path/bin/python" main.py || fail 'Application exited with an error / 软件异常退出，请查看上方错误。'
