# Survey Assistant - Build Script (PowerShell)
# Must be saved as UTF-8 (no BOM) and run with: .\build.ps1

$ErrorActionPreference = 'Stop'
$PROJECT_ROOT = $PSScriptRoot
if (-not $PROJECT_ROOT) { $PROJECT_ROOT = Split-Path -Parent $MyInvocation.MyCommand.Path }

$VENV_PYTHON = Join-Path $PROJECT_ROOT ".venv\Scripts\python.exe"
$PYTHON_SRC  = Join-Path $PROJECT_ROOT "python"
$PYTHON_BUILD = Join-Path $PROJECT_ROOT "python_build"
$PYTHON_BUILD_BACKEND = Join-Path $PYTHON_BUILD "survey_backend"
$ELECTRON_DIR = Join-Path $PROJECT_ROOT "electron"
$VUE_FRONTEND = Join-Path $ELECTRON_DIR "vue-frontend"
$DIST_ELECTRON = Join-Path $ELECTRON_DIR "dist-electron"
$BUILD_DIR = Join-Path $ELECTRON_DIR "build"
$ICON_PATH = Join-Path $BUILD_DIR "icon.ico"

Write-Host "============================================================"
Write-Host " Survey Assistant - Build Script"
Write-Host "============================================================"
Write-Host "Project: $PROJECT_ROOT"
Write-Host ""

# ---------------------------------------------------------------
# Step 0: Clean old build artifacts
# ---------------------------------------------------------------
Write-Host "[Step 0] Cleaning old build artifacts..."
if (Test-Path $PYTHON_BUILD) { Remove-Item -Recurse -Force $PYTHON_BUILD }
if (Test-Path $DIST_ELECTRON) { Remove-Item -Recurse -Force $DIST_ELECTRON }
Write-Host "Done.`n"

# ---------------------------------------------------------------
# Step 1: Copy application icon
# ---------------------------------------------------------------
Write-Host "[Step 1] Checking application icon..."
if (-not (Test-Path $BUILD_DIR)) { New-Item -ItemType Directory -Path $BUILD_DIR | Out-Null }
$srcIcon = Join-Path $PROJECT_ROOT "icon.ico"
if (Test-Path $srcIcon) {
    Copy-Item $srcIcon $ICON_PATH -Force
    Write-Host "  Icon copied: $ICON_PATH"
} else {
    Write-Host "  icon.ico not found at project root, skipping"
}
Write-Host ""

# ---------------------------------------------------------------
# Step 2: Build Vue frontend
# ---------------------------------------------------------------
Write-Host "[Step 2] Building Vue frontend..."
Push-Location $VUE_FRONTEND
try {
    npm install --silent 2>$null
    if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Vue build failed" }
} finally {
    Pop-Location
}
if (-not (Test-Path "$VUE_FRONTEND\public\dist\index.html")) {
    throw "Vue build output not found"
}
Write-Host "Done.`n"

# ---------------------------------------------------------------
# Step 3: Install / upgrade PyInstaller
# ---------------------------------------------------------------
Write-Host "[Step 3] Installing PyInstaller..."
& $VENV_PYTHON -m pip install --upgrade pip -q 2>$null
& $VENV_PYTHON -m pip install pyinstaller -q 2>$null
if ($LASTEXITCODE -ne 0) { throw "PyInstaller install failed" }
Write-Host "Done.`n"

# ---------------------------------------------------------------
# Step 4: Freeze Python backend with PyInstaller
# ---------------------------------------------------------------
Write-Host "[Step 4] Freezing Python backend (PyInstaller onedir)..."
Write-Host "  This may take a few minutes, please wait..."
Write-Host ""

if (Test-Path $PYTHON_BUILD) { Remove-Item -Recurse -Force $PYTHON_BUILD }
New-Item -ItemType Directory -Path $PYTHON_BUILD -Force | Out-Null

$HIDDEN = @(
    "fastapi","uvicorn","uvicorn.loops","uvicorn.loops.auto",
    "uvicorn.protocols","uvicorn.protocols.http","uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets","uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan","uvicorn.lifespan.on",
    "starlette","starlette.applications","starlette.responses","starlette.routing",
    "starlette.middleware","starlette.middleware.cors","starlette.middleware.base","starlette.staticfiles",
    "pydantic","pydantic.base","pydantic.main","pydantic.fields",
    "pydantic_settings","pydantic_settings.base",
    "sse_starlette","sqlalchemy","sqlalchemy.orm","sqlalchemy.ext","sqlalchemy.ext.asyncio",
    "aiosqlite","aiohttp","aiohttp.client","httpx","requests","python_dotenv","PIL","loguru","cryptography","socks",
    "websockets","websockets.legacy","engineio","python_multipart",
    "playwright","playwright.async_api","playwright._impl._api_types",
    "pyee","greenlet","yaml"
)

$DATA_FILES = @(
    "${PYTHON_SRC}\main.py;python",
    "${PYTHON_SRC}\__init__.py;python",
    "${PYTHON_SRC}\core;python\core",
    "${PYTHON_SRC}\api;python\api",
    "${PYTHON_SRC}\schemas;python\schemas"
)

# Create a temporary data directory for packaging (excludes database files)
$TEMP_DATA_DIR = Join-Path $PYTHON_BUILD "temp_data"
if (Test-Path $TEMP_DATA_DIR) { Remove-Item -Recurse -Force $TEMP_DATA_DIR }
New-Item -ItemType Directory -Path $TEMP_DATA_DIR | Out-Null

# Copy only non-database files to temp directory
Get-ChildItem -Path (Join-Path $PROJECT_ROOT "data") -File | Where-Object {
    $_.Extension -ne ".db" -and $_.Extension -ne ".sqlite" -and $_.Extension -ne ".sqlite3"
} | Copy-Item -Destination $TEMP_DATA_DIR -Force

# Add temp data directory to packaging if it has files
if (Get-ChildItem -Path $TEMP_DATA_DIR -File | Measure-Object | Select-Object -ExpandProperty Count) {
    $DATA_FILES += "${TEMP_DATA_DIR};data"
    Write-Host "  Packaged data files from temp directory"
}

$PYI_ARGS = @(
    "--name","survey_backend",
    "--onedir",
    "--console",
    "--clean",
    "--noupx",
    "--disable-windowed-traceback",
    "--distpath", $PYTHON_BUILD,
    "--workpath", (Join-Path $PYTHON_BUILD "build")
)
foreach ($m in $HIDDEN) { $PYI_ARGS += "--hidden-import=$m" }
foreach ($d in $DATA_FILES) { $PYI_ARGS += "--add-data=$d" }
$PYI_ARGS += Join-Path $PYTHON_SRC "main.py"

& $VENV_PYTHON -m PyInstaller @PYI_ARGS
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

if (-not (Test-Path "$PYTHON_BUILD_BACKEND\survey_backend.exe")) {
    throw "survey_backend.exe not found"
}
Write-Host "Done.`n"

# ---------------------------------------------------------------
# Step 5: Clean build outputs from source directories
# ---------------------------------------------------------------
Write-Host "[Step 5] Cleaning build outputs..."
$pythonSrcOut = Join-Path $ELECTRON_DIR "python_src"
if (Test-Path $pythonSrcOut) { Remove-Item -Recurse -Force $pythonSrcOut }
Write-Host "Done.`n"

# ---------------------------------------------------------------
# Step 6: Install Electron dependencies and build NSIS installer
# ---------------------------------------------------------------
Write-Host "[Step 6] Installing Electron dependencies..."
Push-Location $ELECTRON_DIR
try {
    npm install --silent 2>$null
    if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
} finally {
    Pop-Location
}
Write-Host ""

Write-Host "[Step 7] Building NSIS installer..."
Push-Location $ELECTRON_DIR
try {
    npm run electron:build:win
    if ($LASTEXITCODE -ne 0) { throw "Electron build failed" }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "============================================================"
Write-Host " Build Complete!"
Write-Host "============================================================"
Write-Host ""
Write-Host "Installer:"
$exeFiles = Get-ChildItem "$DIST_ELECTRON\*.exe" -ErrorAction SilentlyContinue
if ($exeFiles) {
    foreach ($f in $exeFiles) {
        Write-Host "  $($f.FullName)  ($([math]::Round($f.Length/1MB, 1)) MB)"
    }
} else {
    Write-Host "  (not found)"
}
Write-Host ""
Write-Host "Python backend:"
$beFiles = Get-ChildItem "$PYTHON_BUILD_BACKEND\*.exe" -ErrorAction SilentlyContinue
if ($beFiles) {
    foreach ($f in $beFiles) {
        Write-Host "  $($f.FullName)  ($([math]::Round($f.Length/1MB, 1)) MB)"
    }
}
Write-Host ""