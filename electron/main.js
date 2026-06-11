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

// 配置日志级别
electronLog.transports.file.level = false;
electronLog.transports.console.level = false;

// Windows 控制台编码
if (process.platform === 'win32') {
  try {
    require('child_process').execSync('chcp 65001', { stdio: 'ignore' });
  } catch {}
}

// 创建日志包装器（只记录错误到文件）
const log = {
  _electron: electronLog,
  info: (...args) => {
    // 只输出到控制台，不写文件
    console.log(...args);
  },
  warn: (...args) => {
    // 只输出到控制台，不写文件
    console.warn(...args);
  },
  error: (...args) => {
    // 同时输出到控制台和文件
    console.error(...args);
    electronLog.error(...args);
  }
};

console.log('[Main] Survey Assistant starting...');

// 全局引用，防止被垃圾回收
let mainWindow = null;
let pythonProcess = null;

const PYTHON_PORT = 7898;
// Python 脚本路径（开发模式专用，Windows 风格）
const PYTHON_SCRIPT = path.join(__dirname, '..', 'python', 'main.py').replace(/\//g, '\\');

// 判断是否为打包模式（由 electron-builder 生成）
const isPackaged = app.isPackaged;
// 打包模式下 Python 后端位于 resources/survey_backend
const PACKAGED_PYTHON_EXE = isPackaged
  ? path.join(process.resourcesPath, 'survey_backend', 'survey_backend.exe').replace(/\//g, '\\')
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
  
  while (Date.now() - startTime < maxWait) {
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
      await new Promise(r => setTimeout(r, interval));
    }
  }
  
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

/**
 * 启动 Python 后端服务
 */
function startPythonBackend() {
  // 启动前先杀掉端口 7898 上的旧进程，避免 Address already in use
  killPortProcesses(PYTHON_PORT);

  if (isPackaged) {
    if (!fs.existsSync(PACKAGED_PYTHON_EXE)) {
      log.error('找不到 Python 后端: ' + PACKAGED_PYTHON_EXE);
      return;
    }

    try {
      pythonProcess = spawn(PACKAGED_PYTHON_EXE, [], {
        stdio: ['pipe', 'pipe', 'pipe'],
        cwd: path.dirname(PACKAGED_PYTHON_EXE),
        env: {
          ...process.env,
          PYTHONUNBUFFERED: '1',
          PYTHONIOENCODING: 'utf-8',
          PYTHONUTF8: '1',
        },
        shell: false
      });
    } catch (err) {
      log.error('spawn 失败: ' + err.message);
      return;
    }
  } else if (process.platform === 'win32') {
    // 优先使用项目 .venv（包含所有依赖，包括新增的 aiohttp）
    const projectRoot = path.join(__dirname, '..');
    const venvPython = path.join(projectRoot, '.venv', 'Scripts', 'python.exe');
    if (fs.existsSync(venvPython)) {
      pythonProcess = spawn(venvPython, ['-X', 'utf8=1', '-u', PYTHON_SCRIPT], {
        stdio: ['pipe', 'pipe', 'pipe'],
        cwd: projectRoot,
        env: {
          ...process.env,
          PYTHONUNBUFFERED: '1',
          PYTHONIOENCODING: 'utf-8',
          PYTHONUTF8: '1',
        },
        shell: false
      });
    } else {
      // .venv 不存在时回退到系统 Python
      const PATH = process.env.PATH || '';
      const searchPaths = [
        path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Python'),
        'C:\\Python*',
        'C:\\Program Files\\Python*',
        'C:\\Program Files (x86)\\Python*',
        path.join(process.env.APPDATA || '', 'Python'),
      ];
      const extraPaths = PATH.split(';').filter(p => p);
      const pythonExe = findPythonExecutable(extraPaths, searchPaths);
      if (!pythonExe) {
        log.error('未找到 python.exe，请确保 Python 已安装并加入 PATH');
        return;
      }
      pythonProcess = spawn(pythonExe, ['-X', 'utf8=1', '-u', PYTHON_SCRIPT], {
        stdio: ['pipe', 'pipe', 'pipe'],
        cwd: path.join(__dirname, '..'),
        env: {
          ...process.env,
          PYTHONUNBUFFERED: '1',
          PYTHONIOENCODING: 'utf-8',
          PYTHONUTF8: '1'
        },
        shell: false
      });
    }
  } else {
    // Unix/Mac
    pythonProcess = spawn('python3', ['-u', PYTHON_SCRIPT], {
      stdio: ['pipe', 'pipe', 'pipe'],
      cwd: path.join(__dirname, '..'),
      env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONIOENCODING: 'utf-8' }
    });
  }

  // 捕获标准输出
  pythonProcess.stdout.on('data', (data) => {
    const message = decodeOutput(data).trim();
    if (message) {
      console.log('[Python] ' + message);
    }
  });

  // 捕获标准错误
  pythonProcess.stderr.on('data', (data) => {
    const message = decodeOutput(data).trim();
    if (message) {
      console.error('[Python] ' + message);
    }
  });

  // 处理进程错误
  pythonProcess.on('error', (err) => {
    log.error('启动 Python 进程失败: ' + err.message);
  });

  pythonProcess.on('exit', (code, signal) => {
    if (mainWindow) {
      mainWindow.webContents.send('python-exit', { code });
    }
    if (process.platform === 'win32' && pythonProcess && pythonProcess.pid) {
      spawn('cmd', ['/c', 'taskkill', '/F', '/T', '/PID', String(pythonProcess.pid)], { stdio: 'ignore' });
    }
    pythonProcess = null;

    // 进程退出后自动重启
    startPythonBackend();
  });
}

/**
 * 停止 Python 后端服务
 */
function stopPythonBackend() {
  if (pythonProcess) {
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
  createWindow();
  startPythonBackend();
  
  waitForPythonBackend(30000, 500).then(isReady => {
    if (!isReady) {
      console.warn('[Backend] Python后端未在预期时间内就绪');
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
