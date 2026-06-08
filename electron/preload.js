/**
 * Survey Assistant - Electron Preload Script
 *
 * Bridges IPC between the renderer process and the Python backend.
 * All API calls are tunneled through main.js via ipcRenderer.
 */
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  // Platform info
  platform: process.platform,

  // Python backend lifecycle
  getPythonStatus: () => ipcRenderer.invoke('get-python-status'),
  restartPython: () => ipcRenderer.invoke('restart-python'),

  // Listen for Python exit events
  onPythonExit: (callback) => {
    ipcRenderer.on('python-exit', (event, data) => callback(data));
  },

  // Listen for backend-ready notifications from main process
  onBackendStatus: (callback) => {
    ipcRenderer.on('backend-status', (event, data) => callback(data));
  },

  // ----- Backend API proxy -----
  // Tunnels all HTTP requests to the local Python backend (port 7898),
  // so the renderer never needs to know the host/port in production.

  api: (method, path, body) =>
    ipcRenderer.invoke('backend-api', { method, path, body }),
});
