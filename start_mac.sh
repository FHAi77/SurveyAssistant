#!/usr/bin/env bash
# Survey Assistant - macOS 启停脚本
#
# 用法（在项目根目录执行）:
#   bash start_mac.sh start     启动：Vite 开发服务器 + Electron（Python 后端由 Electron 自动拉起）
#   bash start_mac.sh stop      停止：关闭 Electron / Vite / Python 后端并释放端口
#   bash start_mac.sh restart   重启
#   bash start_mac.sh status    查看运行状态
#
# 首次使用建议: chmod +x start_mac.sh

set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_DIR="$ROOT_DIR/.run"
LOG_DIR="$ROOT_DIR/log"
ELECTRON_DIR="$ROOT_DIR/electron"
VITE_DIR="$ELECTRON_DIR/vue-frontend"

BACKEND_PORT=7898
VITE_PORT=5173

PID_ELECTRON="$RUN_DIR/electron.pid"
PID_VITE="$RUN_DIR/vite.pid"
LOG_ELECTRON="$LOG_DIR/electron-mac.log"
LOG_VITE="$LOG_DIR/vite-mac.log"

# macOS 下直接启动 Electron 可执行文件，保证记录的 PID 就是主进程
ELECTRON_BIN="$ELECTRON_DIR/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"

info() { printf '\033[32m[INFO]\033[0m %s\n' "$*"; }
err() { printf '\033[31m[ERROR]\033[0m %s\n' "$*" >&2; }

pid_alive() {
  local pid="${1:-}"
  [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null
}

read_pid() {
  [[ -f "$1" ]] && tr -d '[:space:]' <"$1"
}

port_pids() {
  lsof -ti tcp:"$1" 2>/dev/null || true
}

http_ok() {
  curl -fsS --max-time 2 "http://127.0.0.1:$1/" >/dev/null 2>&1
}

wait_http() {
  local port="$1" timeout="${2:-60}" i=0
  while ((i < timeout)); do
    http_ok "$port" && return 0
    sleep 1
    i=$((i + 1))
  done
  return 1
}

free_port() {
  local port="$1" pids
  pids="$(port_pids "$port")"
  [[ -z "$pids" ]] && return 0
  info "释放端口 $port（PID: $(echo "$pids" | tr '\n' ' ')）"
  kill $pids 2>/dev/null || true
  for _ in 1 2 3 4 5; do
    sleep 1
    pids="$(port_pids "$port")"
    [[ -z "$pids" ]] && return 0
  done
  kill -9 $pids 2>/dev/null || true
}

check_env() {
  if [[ "$(uname -s)" != "Darwin" ]]; then
    info "提示：当前系统不是 macOS，脚本仍按 macOS 约定执行"
  fi

  command -v npm >/dev/null 2>&1 || { err "未找到 npm，请先安装 Node.js 18+"; exit 1; }

  # 优先使用项目虚拟环境（Electron 以 PATH 中的 python3 启动后端）
  if [[ -x "$ROOT_DIR/.venv/bin/python3" ]]; then
    export PATH="$ROOT_DIR/.venv/bin:$PATH"
  elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    export PATH="$ROOT_DIR/.venv/bin:$PATH"
  fi
  command -v python3 >/dev/null 2>&1 || { err "未找到 python3，请安装 Python 3.11+ 或创建 .venv"; exit 1; }

  if [[ ! -x "$ELECTRON_DIR/node_modules/.bin/electron" ]]; then
    info "安装 Electron 依赖..."
    (cd "$ELECTRON_DIR" && npm install) || { err "Electron 依赖安装失败"; exit 1; }
  fi

  if [[ ! -x "$VITE_DIR/node_modules/.bin/vite" ]]; then
    info "安装前端依赖..."
    (cd "$VITE_DIR" && npm install) || { err "前端依赖安装失败"; exit 1; }
  fi

  mkdir -p "$RUN_DIR" "$LOG_DIR"
}

start_vite() {
  local pid
  pid="$(read_pid "$PID_VITE")"
  if pid_alive "$pid"; then
    info "Vite 已在运行（PID $pid）"
    return 0
  fi

  free_port "$VITE_PORT"
  info "启动 Vite 开发服务器（端口 $VITE_PORT）..."
  (cd "$VITE_DIR" && nohup npm run dev >>"$LOG_VITE" 2>&1 & echo $! >"$PID_VITE")

  if wait_http "$VITE_PORT" 60; then
    info "Vite 已就绪（PID $(read_pid "$PID_VITE")）"
  else
    err "Vite 启动超时，请查看 $LOG_VITE"
    return 1
  fi
}

start_electron() {
  free_port "$BACKEND_PORT"

  info "启动 Electron（Python 后端由主进程自动拉起）..."
  if [[ -x "$ELECTRON_BIN" ]]; then
    (cd "$ELECTRON_DIR" && nohup "$ELECTRON_BIN" . --dev >>"$LOG_ELECTRON" 2>&1 & echo $! >"$PID_ELECTRON")
  else
    (cd "$ELECTRON_DIR" && nohup npm run electron:dev >>"$LOG_ELECTRON" 2>&1 & echo $! >"$PID_ELECTRON")
  fi

  if wait_http "$BACKEND_PORT" 90; then
    info "后端已就绪（PID $(read_pid "$PID_ELECTRON")）"
  else
    err "后端启动超时，请查看 $LOG_ELECTRON"
    return 1
  fi
}

stop_pid() {
  local name="$1" pid_file="$2" pid
  pid="$(read_pid "$pid_file")"
  if ! pid_alive "$pid"; then
    rm -f "$pid_file"
    return 0
  fi

  info "停止 $name（PID $pid）..."
  kill "$pid" 2>/dev/null || true
  for _ in 1 2 3 4 5; do
    sleep 1
    pid_alive "$pid" || break
  done
  if pid_alive "$pid"; then
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$pid_file"
}

do_start() {
  local electron_pid
  electron_pid="$(read_pid "$PID_ELECTRON")"
  if pid_alive "$electron_pid"; then
    err "应用已在运行（PID $electron_pid），如需重启请执行: bash start_mac.sh restart"
    exit 1
  fi

  check_env
  start_vite || exit 1
  start_electron || exit 1

  info "启动完成。日志: $LOG_DIR"
}

do_stop() {
  stop_pid "Electron" "$PID_ELECTRON"
  stop_pid "Vite" "$PID_VITE"
  free_port "$VITE_PORT"
  free_port "$BACKEND_PORT"
  info "已停止（端口 $VITE_PORT / $BACKEND_PORT 已释放）"
}

do_status() {
  local electron_pid vite_pid backend_pid
  electron_pid="$(read_pid "$PID_ELECTRON")"
  vite_pid="$(read_pid "$PID_VITE")"
  backend_pid="$(port_pids "$BACKEND_PORT" | head -1)"

  printf '%-10s %s\n' "Electron:" "$(pid_alive "$electron_pid" && echo "运行中 (PID $electron_pid)" || echo "未运行")"
  printf '%-10s %s\n' "Vite:" "$(pid_alive "$vite_pid" && echo "运行中 (PID $vite_pid)" || echo "未运行")"
  printf '%-10s %s\n' "后端 7898:" "$([[ -n "$backend_pid" ]] && echo "监听中 (PID $backend_pid)" || echo "未监听")"
}

case "${1:-}" in
  start) do_start ;;
  stop) do_stop ;;
  restart)
    do_stop
    do_start
    ;;
  status) do_status ;;
  *)
    echo "用法: bash start_mac.sh {start|stop|restart|status}"
    exit 1
    ;;
esac
