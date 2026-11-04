#!/usr/bin/env bash
# Survey Assistant - macOS 构建脚本
#
# 用法（在项目根目录执行）:
#   bash build_mac.sh
#
# 产物:
#   python_build/survey_backend/          PyInstaller 打包的 Python 后端
#   electron/dist-electron/*.dmg          macOS 安装包（未签名，当前架构）
#
# 首次使用建议: chmod +x build_mac.sh

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SRC="$ROOT_DIR/python"
PYTHON_BUILD="$ROOT_DIR/python_build"
PYTHON_BUILD_APP="$PYTHON_BUILD/survey_backend"
ELECTRON_DIR="$ROOT_DIR/electron"
VUE_DIR="$ELECTRON_DIR/vue-frontend"
DIST_ELECTRON="$ELECTRON_DIR/dist-electron"
TEMP_DATA="$PYTHON_BUILD/temp_data"

info() { printf '\033[32m[INFO]\033[0m %s\n' "$*"; }
err() { printf '\033[31m[ERROR]\033[0m %s\n' "$*" >&2; }

# ── 环境检查 ────────────────────────────────────────────────────────────
if [[ "$(uname -s)" != "Darwin" ]]; then
  err "该脚本仅适用于 macOS，当前系统: $(uname -s)"
  exit 1
fi

if [[ -x "$ROOT_DIR/.venv/bin/python3" ]]; then
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python3"
elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
else
  err "未找到 Python，请安装 Python 3.11+ 或先创建 .venv"
  exit 1
fi

command -v npm >/dev/null 2>&1 || { err "未找到 npm，请先安装 Node.js 18+"; exit 1; }

echo "============================================================"
echo " Survey Assistant - macOS Build"
echo "============================================================"
echo "Project: $ROOT_DIR"
echo "Python:  $PYTHON_BIN"
echo ""

# ── Step 0: 清理旧产物 ──────────────────────────────────────────────────
info "[Step 0] 清理旧构建产物..."
rm -rf "$PYTHON_BUILD" "$DIST_ELECTRON"
info "完成"

# ── Step 1: 构建 Vue 前端 ───────────────────────────────────────────────
info "[Step 1] 构建 Vue 前端..."
(
  cd "$VUE_DIR"
  npm install
  npm run build
)
[[ -f "$VUE_DIR/public/dist/index.html" ]] || { err "Vue 构建产物缺失"; exit 1; }
info "完成"

# ── Step 2: 安装 PyInstaller ────────────────────────────────────────────
info "[Step 2] 安装 PyInstaller..."
"$PYTHON_BIN" -m pip install --upgrade pip -q
"$PYTHON_BIN" -m pip install pyinstaller -q
info "完成"

# ── Step 3: 打包 Python 后端 ────────────────────────────────────────────
info "[Step 3] 打包 Python 后端（PyInstaller onedir）..."
mkdir -p "$PYTHON_BUILD" "$TEMP_DATA"

# 仅打包非数据库文件，避免把开发数据写进安装包
shopt -s nullglob
for f in "$ROOT_DIR"/data/*; do
  case "$f" in
    *.db|*.sqlite|*.sqlite3) ;;
    *) cp -f "$f" "$TEMP_DATA/" ;;
  esac
done
shopt -u nullglob

HIDDEN_IMPORTS=(
  fastapi uvicorn uvicorn.loops uvicorn.loops.auto
  uvicorn.protocols uvicorn.protocols.http uvicorn.protocols.http.auto
  uvicorn.protocols.websockets uvicorn.protocols.websockets.auto
  uvicorn.lifespan uvicorn.lifespan.on
  starlette starlette.applications starlette.responses starlette.routing
  starlette.middleware starlette.middleware.cors starlette.middleware.base starlette.staticfiles
  pydantic pydantic.base pydantic.main pydantic.fields
  pydantic_settings pydantic_settings.base
  sse_starlette sqlalchemy sqlalchemy.orm sqlalchemy.ext sqlalchemy.ext.asyncio
  aiosqlite aiohttp aiohttp.client httpx requests python_dotenv PIL loguru
  cryptography socks websockets websockets.legacy engineio python_multipart
  playwright playwright.async_api playwright._impl._api_types
  pyee greenlet yaml
)

PYI_ARGS=(
  --name survey_backend
  --onedir
  --console
  --clean
  --noupx
  --disable-windowed-traceback
  --distpath "$PYTHON_BUILD"
  --workpath "$PYTHON_BUILD/build"
  --specpath "$PYTHON_BUILD"
)
for m in "${HIDDEN_IMPORTS[@]}"; do
  PYI_ARGS+=("--hidden-import=$m")
done
PYI_ARGS+=(
  "--add-data=$PYTHON_SRC/main.py:python"
  "--add-data=$PYTHON_SRC/__init__.py:python"
  "--add-data=$PYTHON_SRC/core:python/core"
  "--add-data=$PYTHON_SRC/api:python/api"
  "--add-data=$PYTHON_SRC/schemas:python/schemas"
)
if [[ -n "$(ls -A "$TEMP_DATA" 2>/dev/null)" ]]; then
  PYI_ARGS+=("--add-data=$TEMP_DATA:data")
fi
PYI_ARGS+=("$PYTHON_SRC/main.py")

"$PYTHON_BIN" -m PyInstaller "${PYI_ARGS[@]}"

[[ -x "$PYTHON_BUILD_APP/survey_backend" ]] || { err "Python 后端打包产物缺失: $PYTHON_BUILD_APP/survey_backend"; exit 1; }
info "完成"

# ── Step 4: 安装 Electron 依赖 ──────────────────────────────────────────
info "[Step 4] 安装 Electron 依赖..."
(cd "$ELECTRON_DIR" && npm install)
info "完成"

# ── Step 5: 生成 macOS 安装包 ───────────────────────────────────────────
ARCH="$(uname -m)"
case "$ARCH" in
  arm64) ELECTRON_ARCH="--arm64" ;;
  x86_64) ELECTRON_ARCH="--x64" ;;
  *) ELECTRON_ARCH="" ;;
esac

info "[Step 5] 构建 macOS 安装包（$ARCH，未签名）..."
export CSC_IDENTITY_AUTO_DISCOVERY=false
(
  cd "$ELECTRON_DIR"
  ./node_modules/.bin/electron-builder --mac $ELECTRON_ARCH
)
info "完成"

echo ""
echo "============================================================"
echo " 构建完成"
echo "============================================================"
echo ""
echo "macOS 安装包:"
find "$DIST_ELECTRON" -maxdepth 1 \( -name "*.dmg" -o -name "*.zip" \) -print 2>/dev/null || true
echo ""
echo "Python 后端:"
echo "  $PYTHON_BUILD_APP"
echo ""
