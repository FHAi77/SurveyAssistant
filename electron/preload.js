/**
 * Survey Assistant - Electron 预加载脚本
 * 
 * 作者: zhandi1949@gmail.com wx:fhai7890
 * 
 * 在渲染进程和主进程之间建立安全的通信桥梁
 */
const { contextBridge, ipcRenderer } = require('electron');

// 向渲染进程暴露安全的方法
contextBridge.exposeInMainWorld('electronAPI', {
  // Python 后端状态
  getPythonStatus: () => ipcRenderer.invoke('get-python-status'),
  restartPython: () => ipcRenderer.invoke('restart-python'),

  // 监听 Python 退出事件
  onPythonExit: (callback) => {
    ipcRenderer.on('python-exit', (event, data) => callback(data));
  },

  // 平台信息
  platform: process.platform
});

console.log('预加载脚本已加载');
