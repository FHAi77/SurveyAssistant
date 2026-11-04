/**
 * Survey Assistant - Electron 主进程
 * 
 * 作者: zhandi1949@gmail.com wx:fhai7890
 * 
 * 负责管理应用窗口、启动 Python 后端进程、处理 IPC 通信
 */
const { app, BrowserWindow, ipcMain, Menu } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');
const electronLog = require('electron-log');

// 禁用默认菜单
Menu.setApplicationMenu(null);

// 判断是否为打包模式（由 electron-builder 生成）
const isPackaged = app.isPackaged;

// ============================================================
// 日志配置
// ============================================================
// 日志文件放在安装目录（打包模式）或项目根目录（开发模式）
const LOG_DIR = isPackaged
  ? path.join(path.dirname(process.execPath), 'log')
  : path.join(__dirname, '..', 'log');
try {
  fs.mkdirSync(LOG_DIR, { recursive: true });
} catch {}

// 配置 electron-log：文件日志记录 warn+，控制台不重复输出（由 console.* 负责）
electronLog.transports.file.resolvePath = () => path.join(LOG_DIR, 'electron-main.log');
electronLog.transports.file.level = 'warn';
electronLog.transports.file.maxSize = 10 * 1024 * 1024; // 10MB
electronLog.transports.console.level = false;

// Windows 控制台编码
if (process.platform === 'win32') {
  try {
    require('child_process').execSync('chcp 65001', { stdio: 'ignore' });
  } catch {}
}

// 创建日志包装器：所有级别都同时输出到控制台和文件
const log = {
  _electron: electronLog,
  info: (...args) => {
    const msg = args.map(a => (typeof a === 'object' ? JSON.stringify(a) : String(a))).join(' ');
    console.log(...args);
    electronLog.info(msg);
  },
  warn: (...args) => {
    const msg = args.map(a => (typeof a === 'object' ? JSON.stringify(a) : String(a))).join(' ');
    console.warn(...args);
    electronLog.warn(msg);
  },
  error: (...args) => {
    const msg = args.map(a => (typeof a === 'object' ? JSON.stringify(a) : String(a))).join(' ');
    console.error(...args);
    electronLog.error(msg);
  }
};

console.log('[Main] Survey Assistant starting...');

// 全局引用，防止被垃圾回收
let mainWindow = null;
let pythonProcess = null;

const PYTHON_PORT = 7898;
// Python 脚本路径（开发模式专用）
// Windows 下沿用反斜杠，macOS / Linux 保持原生的正斜杠路径
const PYTHON_SCRIPT = process.platform === 'win32'
  ? path.join(__dirname, '..', 'python', 'main.py').replace(/\//g, '\\')
  : path.join(__dirname, '..', 'python', 'main.py');

// 判断是否为打包模式（由 electron-builder 生成）
// 打包模式下 Python 后端位于 resources/survey_backend
// Windows 下为 survey_backend.exe，macOS / Linux 下为无后缀的可执行文件
const PACKAGED_PYTHON_EXE = isPackaged
  ? path.join(
      process.resourcesPath,
      'survey_backend',
      process.platform === 'win32' ? 'survey_backend.exe' : 'survey_backend'
    )
  : null;

/**
 * 创建主窗口
 */
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 1024,
    minHeight: 700,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js')
    },
    title: 'Survey Assistant',
    show: false,
    backgroundColor: '#001529'
  });

  // 立即显示窗口
  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
  });

  // isDev = true  => Vite dev server at http://localhost:5173
  // isDev = false => packaged mode (nsis installed or win-unpacked)
  //   __dirname = .../resources/app/  (asar: false)
  //   extraResources from=vue-frontend/public/dist to=dist => .../resources/dist/
  const isDev = process.argv.includes('--dev');

  // 打包后的前端资源位于 resources/dist
  const extraDistPath = isPackaged
    ? path.join(process.resourcesPath, 'dist')
    : path.join(__dirname, '..', 'dist');
  const frontendIndex = path.join(extraDistPath, 'index.html');

  if (isDev) {
    mainWindow.loadURL('http://localhost:5173');
  } else if (fs.existsSync(frontendIndex)) {
    mainWindow.loadFile(frontendIndex);
  } else {
    // Fallback: dev build output
    const devDistPath = path.join(__dirname, '..', '..', 'dist');
    const devIndex = path.join(devDistPath, 'index.html');
    if (fs.existsSync(devIndex)) {
      mainWindow.loadFile(devIndex);
    } else {
      log.error('前端资源未找到');
    }
  }
  mainWindow.webContents.session.clearCache();

  // 处理窗口关闭事件
  mainWindow.on('closed', () => {
    mainWindow = null;
  });

  // 开发模式下自动打开 DevTools 并启用热重载
  if (process.argv.includes('--dev')) {
    mainWindow.webContents.openDevTools();
    
    // 启用热重载 - 监视前端文件变化
    setupHotReload();
  }

  // 注册 F12 和 Ctrl+Shift+I 快捷键打开开发者工具
  mainWindow.webContents.on('before-input-event', (event, input) => {
    if (input.key === 'F12' || (input.control && input.shift && input.key.toLowerCase() === 'i')) {
      mainWindow.webContents.toggleDevTools();
      event.preventDefault();
    }
  });
}

/**
 * 设置热重载 - 监视前端文件变化自动刷新
 */
function setupHotReload() {
  try {
    const chokidar = require('chokidar');
    const publicPath = path.join(__dirname, '..', 'vue-frontend', 'src');
    
    // 监视前端文件
    const watcher = chokidar.watch([
      path.join(publicPath, '**/*.vue'),
      path.join(publicPath, '**/*.js'),
      path.join(publicPath, '**/*.css')
    ], {
      ignored: /node_modules/,
      persistent: true,
      ignoreInitial: true
    });
    
    let reloadTimeout = null;
    
    watcher.on('change', (filePath) => {
      // 防抖
      if (reloadTimeout) {
        clearTimeout(reloadTimeout);
      }
      
      reloadTimeout = setTimeout(() => {
        if (mainWindow && !mainWindow.isDestroyed()) {
          mainWindow.webContents.reloadIgnoringCache();
        }
      }, 300);
    });
  } catch (err) {
    // 热重载失败，静默忽略
  }
}

/**
 * 查找 Python 可执行文件路径
 */
function findPythonExecutable(extraPaths, searchPaths) {
  const fs = require('fs');
  const pathModule = require('path');

  // 先从 PATH 中查找
  for (const dir of extraPaths) {
    const exe = pathModule.join(dir, 'python.exe');
    if (fs.existsSync(exe)) return exe;
    // 也检查 Scripts 目录（虚拟环境）
    const scripts = pathModule.join(dir, 'Scripts', 'python.exe');
    if (fs.existsSync(scripts)) return scripts;
  }

  // 从常见安装路径中查找
  for (const base of searchPaths) {
    try {
      const matches = require('child_process').execSync(
        `dir /s /b "${base}\\python.exe" 2>nul`,
        { encoding: 'utf-8', maxBuffer: 64 * 1024 * 1024, timeout: 10000 }
      );
      const lines = matches.trim().split('\r\n');
      if (lines.length > 0 && lines[0]) {
        return lines[lines.length - 1].trim();
      }
    } catch {}
  }

  // 回退到 PATH 中的 python
  for (const dir of extraPaths) {
    const exe = pathModule.join(dir, 'python.exe');
    if (fs.existsSync(exe)) return exe;
  }

  return null;
}

/**
 * 解码 Windows 命令行输出（UTF-8）
 */
function decodeOutput(buffer) {
  try {
    return buffer.toString('utf-8');
  } catch {
    return buffer.toString('ascii');
  }
}

/**
 * 等待 Python 后端就绪
 */
async function waitForPythonBackend(maxWait = 30000, interval = 500) {
  const http = require('http');
  const startTime = Date.now();
  let lastError = null;
  let checkCount = 0;

  while (Date.now() - startTime < maxWait) {
    checkCount++;
    try {
      const isReady = await new Promise((resolve, reject) => {
        const req = http.get('http://127.0.0.1:7898/api/v1/health', (res) => {
          let data = '';
          res.on('data', chunk => data += chunk);
          res.on('end', () => {
            if (res.statusCode === 200) {
              resolve(true);
            } else {
              reject(new Error(`Status: ${res.statusCode}`));
            }
          });
        });
        req.on('error', (err) => {
          reject(err);
        });
        req.setTimeout(2000, () => {
          req.destroy();
          reject(new Error('Timeout'));
        });
      });

      if (isReady) {
        return true;
      }
    } catch (err) {
      lastError = err.message;
      // 每 5 次检查记录一次日志，避免日志过多
      if (checkCount % 5 === 0) {
        log.info(`[BackendCheck] 第 ${checkCount} 次检查未就绪: ${err.message}`);
      }
      await new Promise(r => setTimeout(r, interval));
    }
  }

  log.error(`[BackendCheck] 后端在 ${maxWait}ms 内未就绪，最后一次错误: ${lastError}`);
  return false;
}

/**
 * 杀掉占用指定端口的所有进程（Windows）
 */
function killPortProcesses(port) {
  if (process.platform !== 'win32') return;
  try {
    const { execSync } = require('child_process');
    // 用 netstat 查找端口占用进程
    const output = execSync(`netstat -ano`, { encoding: 'utf8', timeout: 10000 });
    for (const line of output.split('\n')) {
      if (line.includes(`:${port}`) && line.includes('LISTENING')) {
        const parts = line.trim().split(/\s+/);
        const pid = parts[parts.length - 1];
        if (pid && /^\d+$/.test(pid)) {
          try {
            execSync(`taskkill /F /PID ${pid}`, { stdio: 'ignore', timeout: 5000 });
          } catch {}
        }
      }
    }
  } catch (err) {
    // 忽略错误，继续尝试启动
  }
}

// Python 后端自动重启计数器
let pythonRestartCount = 0;
const MAX_PYTHON_RESTARTS = 5;

/**
 * 启动 Python 后端服务
 */
function startPythonBackend() {
  // 启动前先杀掉端口 7898 上的旧进程，避免 Address already in use
  killPortProcesses(PYTHON_PORT);

  log.info('============================================');
  log.info(`[PythonBackend] 开始启动后端 (isPackaged=${isPackaged})`);
  log.info(`[PythonBackend] resourcesPath=${process.resourcesPath}`);
  log.info(`[PythonBackend] execPath=${process.execPath}`);
  log.info(`[PythonBackend] __dirname=${__dirname}`);

  let exePath = null;
  let args = [];
  let cwd = null;

  if (isPackaged) {
    exePath = PACKAGED_PYTHON_EXE;
    args = [];
    cwd = path.dirname(PACKAGED_PYTHON_EXE);

    log.info(`[PythonBackend] 打包模式，检查 EXE 路径: ${exePath}`);
    log.info(`[PythonBackend] EXE 存在性: ${fs.existsSync(exePath)}`);

    if (!fs.existsSync(exePath)) {
      log.error(`[PythonBackend] 找不到 Python 后端: ${exePath}`);
      // 列出 resourcesPath 内容，帮助诊断
      try {
        const items = fs.readdirSync(process.resourcesPath);
        log.error(`[PythonBackend] resourcesPath 内容: ${JSON.stringify(items)}`);
      } catch (e) {
        log.error(`[PythonBackend] 无法读取 resourcesPath: ${e.message}`);
      }
      return;
    }

    // 列出 EXE 所在目录的内容，帮助诊断
    try {
      const items = fs.readdirSync(cwd);
      log.info(`[PythonBackend] EXE 目录内容: ${JSON.stringify(items)}`);
    } catch (e) {
      log.warn(`[PythonBackend] 无法读取 EXE 目录: ${e.message}`);
    }
  } else if (process.platform === 'win32') {
    // 优先使用项目 .venv
    const projectRoot = path.join(__dirname, '..');
    const venvPython = path.join(projectRoot, '.venv', 'Scripts', 'python.exe');
    if (fs.existsSync(venvPython)) {
      exePath = venvPython;
      args = ['-X', 'utf8=1', '-u', PYTHON_SCRIPT];
      cwd = projectRoot;
      log.info(`[PythonBackend] 开发模式，使用 .venv: ${exePath}`);
    } else {
      const PATH = process.env.PATH || '';
      const searchPaths = [
        path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Python'),
        'C:\\Python*',
        'C:\\Program Files\\Python*',
        'C:\\Program Files (x86)\\Python*',
        path.join(process.env.APPDATA || '', 'Python'),
      ];
      const extraPaths = PATH.split(';').filter(p => p);
      exePath = findPythonExecutable(extraPaths, searchPaths);
      if (!exePath) {
        log.error('[PythonBackend] 未找到 python.exe，请确保 Python 已安装并加入 PATH');
        return;
      }
      args = ['-X', 'utf8=1', '-u', PYTHON_SCRIPT];
      cwd = path.join(__dirname, '..');
      log.info(`[PythonBackend] 开发模式，使用系统 Python: ${exePath}`);
    }
  } else {
    exePath = 'python3';
    args = ['-u', PYTHON_SCRIPT];
    cwd = path.join(__dirname, '..');
    log.info(`[PythonBackend] Unix/Mac 模式: ${exePath}`);
  }

  log.info(`[PythonBackend] spawn: exe="${exePath}", args=${JSON.stringify(args)}, cwd="${cwd}"`);

  try {
    pythonProcess = spawn(exePath, args, {
      stdio: ['pipe', 'pipe', 'pipe'],
      cwd: cwd,
      env: {
        ...process.env,
        PYTHONUNBUFFERED: '1',
        PYTHONIOENCODING: 'utf-8',
        PYTHONUTF8: '1',
      },
      shell: false
    });
  } catch (err) {
    log.error(`[PythonBackend] spawn 失败: ${err.message}`);
    log.error(err.stack || '');
    return;
  }

  log.info(`[PythonBackend] Python 进程已创建，PID=${pythonProcess.pid}`);

  // 捕获标准输出 → 同时输出到控制台和日志文件
  pythonProcess.stdout.on('data', (data) => {
    const message = decodeOutput(data).trim();
    if (message) {
      console.log('[Python] ' + message);
      log.info('[Python stdout] ' + message);
    }
  });

  // 捕获标准错误 → 同时输出到控制台和日志文件
  pythonProcess.stderr.on('data', (data) => {
    const message = decodeOutput(data).trim();
    if (message) {
      console.error('[Python] ' + message);
      log.error('[Python stderr] ' + message);
    }
  });

  // 处理进程 spawn 错误（如 ENOENT）
  pythonProcess.on('error', (err) => {
    log.error(`[PythonBackend] Python 进程 spawn 错误: ${err.message}`);
    log.error(err.stack || '');
  });

  // 处理进程退出
  pythonProcess.on('exit', (code, signal) => {
    log.warn(`[PythonBackend] Python 进程退出: code=${code}, signal=${signal}`);
    if (mainWindow) {
      mainWindow.webContents.send('python-exit', { code, signal });
    }
    if (process.platform === 'win32' && pythonProcess && pythonProcess.pid) {
      spawn('cmd', ['/c', 'taskkill', '/F', '/T', '/PID', String(pythonProcess.pid)], { stdio: 'ignore' });
    }
    pythonProcess = null;

    // 限制自动重启次数，防止无限崩溃循环
    pythonRestartCount++;
    if (pythonRestartCount > MAX_PYTHON_RESTARTS) {
      log.error(`[PythonBackend] Python 后端已崩溃 ${pythonRestartCount} 次，超过最大限制 ${MAX_PYTHON_RESTARTS}，停止自动重启。`);
      return;
    }
    log.warn(`[PythonBackend] 自动重启 Python 后端 (${pythonRestartCount}/${MAX_PYTHON_RESTARTS})...`);
    startPythonBackend();
  });
}

/**
 * 停止 Python 后端服务
 */
function stopPythonBackend() {
  if (pythonProcess) {
    log.info(`[PythonBackend] 正在停止 Python 进程 PID=${pythonProcess.pid}`);
    if (process.platform === 'win32') {
      spawn('cmd', ['/c', 'taskkill', '/F', '/T', '/PID', String(pythonProcess.pid)], { stdio: 'ignore' });
    } else {
      pythonProcess.kill('SIGTERM');
    }
    pythonProcess = null;
  }
}

// IPC 处理器
ipcMain.handle('get-python-status', async () => {
  return pythonProcess !== null;
});

ipcMain.handle('restart-python', async () => {
  log.info('[PythonBackend] 收到手动重启请求，重置重启计数器');
  pythonRestartCount = 0;
  stopPythonBackend();
  startPythonBackend();
  return true;
});

// Proxy all backend API calls from renderer → Python backend (port 7898)
const http = require('http');

function httpRequest(method, hostname, port, path, body) {
  return new Promise((resolve, reject) => {
    const bodyStr = body ? JSON.stringify(body) : undefined;
    const options = {
      hostname,
      port,
      path,
      method: method || 'GET',
      headers: bodyStr
        ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(bodyStr) }
        : {},
    };
    const req = http.request(options, (res) => {
      let data = '';
      res.on('data', chunk => { data += chunk; });
      res.on('end', () => {
        try { resolve(JSON.parse(data)); }
        catch { resolve({ raw: data, status: res.statusCode }); }
      });
    });
    req.on('error', reject);
    req.setTimeout(30000, () => { req.destroy(); reject(new Error('Request timeout')); });
    if (bodyStr) req.write(bodyStr);
    req.end();
  });
}

ipcMain.handle('backend-api', async (event, { method, path, body }) => {
  const API_PREFIX = '/api/v1';
  const fullPath = path.startsWith(API_PREFIX) ? path : `${API_PREFIX}${path}`;
  try {
    const result = await httpRequest(method, '127.0.0.1', PYTHON_PORT, fullPath, body);
    return { success: true, data: result };
  } catch (err) {
    return { success: false, error: err.message };
  }
});

// 应用生命周期
app.whenReady().then(async () => {
  log.info('[Main] app.whenReady 触发');
  createWindow();
  startPythonBackend();

  log.info('[Main] 等待 Python 后端就绪（最多 30s）...');
  waitForPythonBackend(30000, 500).then(isReady => {
    if (!isReady) {
      log.error('[Main] Python 后端未在 30s 内就绪，请检查 log/electron-main.log 和 log/survey_assistant.log');
    } else {
      log.info('[Main] Python 后端已就绪');
    }
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send('backend-status', { ready: isReady });
    }
  });
});

app.on('window-all-closed', () => {
  stopPythonBackend();
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    createWindow();
  }
});

app.on('before-quit', () => {
  stopPythonBackend();
});

// 处理未捕获的异常
process.on('uncaughtException', (error) => {
  log.error('未捕获的异常: ' + error.message);
});

process.on('unhandledRejection', (reason, promise) => {
  log.error('未处理的拒绝: ' + String(reason));
  if (reason && reason.stack) {
    log.error(reason.stack);
  }
});
