/**
 * Survey Assistant - Electron 主进程
 * 
 * 作者: zhandi1949@gmail.com wx:fhai7890
 * 
 * 负责管理应用窗口、启动 Python 后端进程、处理 IPC 通信
 */
const { app, BrowserWindow, ipcMain, Menu } = require('electron');
const path = require('path');
const { spawn } = require('child_process');
const electronLog = require('electron-log');

// 禁用默认菜单
Menu.setApplicationMenu(null);

// 配置日志文件
electronLog.transports.file.level = 'info';
electronLog.transports.console.level = 'debug';

// Windows 控制台编码
if (process.platform === 'win32') {
  try {
    require('child_process').execSync('chcp 65001', { stdio: 'ignore' });
  } catch {}
}

// 创建简单的日志包装器
const log = {
  _electron: electronLog,
  info: (...args) => {
    const msg = args.map(a => String(typeof a === 'object' ? JSON.stringify(a) : a)).join(' ');
    console.log(msg);
    electronLog.info(msg);
  },
  warn: (...args) => {
    const msg = args.map(a => String(typeof a === 'object' ? JSON.stringify(a) : a)).join(' ');
    console.warn(msg);
    electronLog.warn(msg);
  },
  error: (...args) => {
    const msg = args.map(a => String(typeof a === 'object' ? JSON.stringify(a) : a)).join(' ');
    console.error(msg);
    electronLog.error(msg);
  }
};

log.info('应用程序启动中...');

// 全局引用，防止被垃圾回收
let mainWindow = null;
let pythonProcess = null;

const PYTHON_PORT = 7898;
// Python 脚本路径（Windows 风格）
const PYTHON_SCRIPT = path.join(__dirname, '..', 'python', 'main.py').replace(/\//g, '\\');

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

  // 立即显示窗口（使用背景色避免白屏）
  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
    log.info('主窗口已显示');
  });

  // 判断是开发模式还是生产模式
  const isDev = process.argv.includes('--dev');
  const distPath = path.join(__dirname, '..', 'vue-frontend', 'public', 'dist');
  const fs = require('fs');
  
  // 先加载页面，再清除缓存（减少等待时间）
  if (isDev || !fs.existsSync(path.join(distPath, 'index.html'))) {
    // 开发模式：加载 Vite 开发服务器
    log.info('开发模式：连接到 Vite 开发服务器 http://localhost:5173');
    mainWindow.loadURL('http://localhost:5173');
  } else {
    // 生产模式：加载构建后的文件
    log.info('生产模式：加载构建后的文件');
    mainWindow.loadFile(path.join(distPath, 'index.html'));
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
    
    log.info('启用热重载，监视目录:', publicPath);
    
    // 监视 public 目录下的 html, css, js 文件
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
      log.info(`文件变化: ${path.basename(filePath)}`);
      
      // 防抖，避免短时间内多次刷新
      if (reloadTimeout) {
        clearTimeout(reloadTimeout);
      }
      
      reloadTimeout = setTimeout(() => {
        if (mainWindow && !mainWindow.isDestroyed()) {
          log.info('重新加载页面...');
          mainWindow.webContents.reloadIgnoringCache();
        }
      }, 300);
    });
    
    log.info('热重载已启用，修改文件后自动刷新');
  } catch (err) {
    log.warn('热重载启用失败:', err.message);
    log.info('提示: 按 Ctrl+R 可手动刷新页面');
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
        log.info('Python 后端已就绪');
        return true;
      }
    } catch (err) {
      lastError = err.message;
      await new Promise(r => setTimeout(r, interval));
    }
  }
  
  log.error(`等待 Python 后端超时，最后错误: ${lastError}`);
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
            log.info(`已终止端口 ${port} 上的旧进程 PID=${pid}`);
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
  log.info('正在启动 Python 后端...');
  log.info(`Python 脚本路径: ${PYTHON_SCRIPT}`);

  // 启动前先杀掉端口 7898 上的旧进程，避免 Address already in use
  killPortProcesses(PYTHON_PORT);

  // Windows: 查找 python.exe 并直接启动，强制 UTF-8 模式
  if (process.platform === 'win32') {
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
    log.info(`找到 Python: ${pythonExe}`);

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
      log.info(`Python: ${message}`);
    }
  });

  // 捕获标准错误
  pythonProcess.stderr.on('data', (data) => {
    const message = decodeOutput(data).trim();
    if (message) {
      log.warn(`Python 警告: ${message}`);
    }
  });

  // 处理进程错误
  pythonProcess.on('error', (err) => {
    log.error(`启动 Python 进程失败: ${err.message}`);
  });

  pythonProcess.on('exit', (code, signal) => {
    log.info(`Python 进程退出，代码 ${code}, 信号 ${signal}`);
    if (mainWindow) {
      mainWindow.webContents.send('python-exit', { code });
    }
    if (process.platform === 'win32' && pythonProcess && pythonProcess.pid) {
      spawn('cmd', ['/c', 'taskkill', '/F', '/T', '/PID', String(pythonProcess.pid)], { stdio: 'ignore' });
    }
    pythonProcess = null;

    // 进程退出后自动重启（用户点击重启按钮导致）
    log.info('自动重新启动 Python 后端...');
    startPythonBackend();
  });

  log.info('Python 后端进程已启动');
}

/**
 * 停止 Python 后端服务
 */
function stopPythonBackend() {
  if (pythonProcess) {
    log.info('正在停止 Python 后端...');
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

// 应用生命周期
app.whenReady().then(async () => {
  log.info('应用已就绪');
  
  // 先创建窗口并立即显示，让用户感知到应用正在启动
  createWindow();
  
  // 在后台启动 Python 后端（不阻塞窗口显示）
  startPythonBackend();
  
  // 异步等待 Python 后端就绪，不阻塞 UI
  waitForPythonBackend(30000, 500).then(isReady => {
    if (!isReady) {
      log.warn('Python 后端未在预期时间内就绪');
    }
    // 通知前端后端状态
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send('backend-status', { ready: isReady });
    }
  });
});

app.on('window-all-closed', () => {
  log.info('所有窗口已关闭');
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
  log.info('应用程序正在退出...');
  stopPythonBackend();
});

// 处理未捕获的异常
process.on('uncaughtException', (error) => {
  log.error('未捕获的异常:', error);
});

process.on('unhandledRejection', (reason, promise) => {
  log.error('未处理的拒绝:', reason);
});

log.info('主进程初始化完成');
