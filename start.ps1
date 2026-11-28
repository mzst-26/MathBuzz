# MathBuzz for Windows PowerShell, the same steps as ./start.
#
#   .\start.cmd              set up (first run), start Ollama if needed, run the app, open the browser
#   .\start.cmd --demo       run with a built-in stand-in model (no AI runtime needed)
#   .\start.cmd --no-browser do not open a browser tab
#   .\start.cmd --no-setup   skip the first run setup (it only installs Ollama if it is missing)
#   .\start.cmd --test       run the automated tests
#   .\start.cmd --get-voice [phonon|pocket|kokoro]   install a local natural voice
#
# Everything stays in this folder: .venv\ (Python packages), data\ (your spaces and files).
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$Root = $PSScriptRoot

$Demo = $false; $Pull = $false; $Test = $false; $Voice = $false; $NoSetup = $false
$AppArgs = @(); $VoiceArgs = @()
if ($args -contains "--get-voice") {
  $Voice = $true
  foreach ($a in $args) { if ($a -ne "--get-voice") { $VoiceArgs += $a } }
} else {
  foreach ($a in $args) {
    switch ($a) {
      "--demo" { $Demo = $true; $AppArgs += "--demo" }
      "--pull" { $Pull = $true }
      "--test" { $Test = $true }
      "--no-setup" { $NoSetup = $true }
      "-h" { Get-Content $PSCommandPath -TotalCount 12; exit 0 }
      "--help" { Get-Content $PSCommandPath -TotalCount 12; exit 0 }
      default { $AppArgs += $a }
    }
  }
}

function Say($text) { Write-Host $text -ForegroundColor White }
function Note($text) { Write-Host "  $text" }
function Die($text) { Write-Host $text -ForegroundColor Red; exit 1 }

# ---- 1. Python environment -------------------------------------------------------------------
$Venv = Join-Path $Root ".venv"
$PyBin = Join-Path $Venv "Scripts\python.exe"
$Stamp = Join-Path $Venv ".la-stamp"
$needsEnv = (-not (Test-Path (Join-Path $Venv "Scripts\learn-anything.exe"))) -or
  ((Test-Path $Stamp) -and (((Get-Item "pyproject.toml").LastWriteTime -gt (Get-Item $Stamp).LastWriteTime) -or
    ((Test-Path "uv.lock") -and ((Get-Item "uv.lock").LastWriteTime -gt (Get-Item $Stamp).LastWriteTime))))
if ($needsEnv) {
  if (Get-Command uv -ErrorAction SilentlyContinue) {
    Say "Setting up Python packages (uv)..."
    uv sync --inexact --extra dev --quiet
    if ($LASTEXITCODE -ne 0) { Die "uv sync failed." }
  } else {
    $py = $null
    foreach ($name in @("py", "python3", "python")) {
      if (Get-Command $name -ErrorAction SilentlyContinue) { $py = $name; break }
    }
    if (-not $py) { Die "Python 3.11 or newer is required. Install it with: winget install --scope user Python.Python.3.12  (or: winget install astral-sh.uv) and run start.cmd again." }
    & $py -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
    if ($LASTEXITCODE -ne 0) { Die "Python 3.11 or newer is required. Try: winget install astral-sh.uv" }
    Say "Setting up Python packages (pip)..."
    & $py -m venv $Venv
    & $PyBin -m pip install --quiet --upgrade pip
    & $PyBin -m pip install --quiet -e ".[dev]"
    if ($LASTEXITCODE -ne 0) { Die "pip install failed." }
  }
  New-Item -ItemType File -Force -Path $Stamp | Out-Null
}

# ---- natural voice (only when asked) ---------------------------------------------------------
if ($Voice) {
  Say "Installing a natural voice..."
  & $PyBin -m learnanything.voice_install @VoiceArgs
  exit $LASTEXITCODE
}

# ---- 2. Web interface ------------------------------------------------------------------------
$dist = Join-Path $Root "web\dist\index.html"
if (-not (Test-Path $dist)) {
  if (Get-Command npm -ErrorAction SilentlyContinue) {
    Say "Building the web interface..."
    Push-Location web
    npm ci --no-audit --no-fund --silent
    npx --no-install vite build --outDir dist --emptyOutDir | Out-Null
    Pop-Location
    if (-not (Test-Path $dist)) { Die "The web interface could not be built. Run: cd web; npm ci; npm run build" }
  } else {
    Die "The web interface needs building and Node.js is not installed. Run: winget install --scope user OpenJS.NodeJS.LTS and start again."
  }
}

# ---- tests -----------------------------------------------------------------------------------
if ($Test) {
  Say "Running backend tests..."
  & $PyBin -m pytest -q
  exit $LASTEXITCODE
}

# ---- first run setup -------------------------------------------------------------------------
# No data\setup-done.json yet: install Ollama (the local AI runtime) if it is missing, then mark setup done.
# Skipped with -Demo and -NoSetup. No Learn Anything starter set is downloaded.
$Marker = Join-Path $Root "data\setup-done.json"
if ((-not $Demo) -and (-not $NoSetup) -and (-not (Test-Path $Marker))) {
  Say "First run: setting up this computer..."
  $localOllama = Join-Path $Root "data\runtimes\ollama\ollama.exe"
  if ((-not (Get-Command ollama -ErrorAction SilentlyContinue)) -and (-not (Test-Path $localOllama))) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
      Note "winget is not available. Install Ollama from https://ollama.com/download, then run start.cmd again."
      exit 1
    }
    Say "Installing Ollama (winget)..."
    winget install --id Ollama.Ollama -e --accept-source-agreements --accept-package-agreements
    # winget can exit non-zero for "already installed" and PATH is not refreshed in this window, so check the files
    $env:Path = "$env:LOCALAPPDATA\Programs\Ollama;$env:Path"
    if ((-not (Get-Command ollama -ErrorAction SilentlyContinue)) -and (-not (Test-Path (Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe")))) {
      Die "Ollama could not be found after installing it. Open a new terminal and run start.cmd again, or install it from https://ollama.com/download."
    }
  }
  New-Item -ItemType Directory -Force -Path (Join-Path $Root "data") | Out-Null
  New-Item -ItemType File -Force -Path $Marker | Out-Null
}

# ---- 3. Local AI runtime (Ollama) ------------------------------------------------------------
$Started = $null
# a portable Ollama unpacked into data\runtimes is used like an installed one (as ./start does)
$localOllamaDir = Join-Path $Root "data\runtimes\ollama"
if (Test-Path (Join-Path $localOllamaDir "ollama.exe")) { $env:Path = "$localOllamaDir;$env:Path" }
if (-not $Demo) {
  $stateText = & $PyBin -m learnanything.preflight
  $state = $stateText | ConvertFrom-Json
  if (-not $state.reachable -and $state.provider -eq "ollama") {
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    $path = $null
    if ($ollama) { $path = $ollama.Source }
    $local = Join-Path $Root "data\runtimes\ollama\ollama.exe"
    if ((-not $path) -and (Test-Path $local)) { $path = $local }
    if ($path) {
      Say "Starting Ollama..."
      New-Item -ItemType Directory -Force -Path data | Out-Null
      if (-not $env:OLLAMA_KV_CACHE_TYPE) { $env:OLLAMA_KV_CACHE_TYPE = "q8_0" }
      if (-not $env:OLLAMA_FLASH_ATTENTION) { $env:OLLAMA_FLASH_ATTENTION = "1" }
      $env:OLLAMA_MAX_LOADED_MODELS = "1"; $env:OLLAMA_NUM_PARALLEL = "1"; $env:OLLAMA_KEEP_ALIVE = "2m"
      $Started = Start-Process -FilePath $path -ArgumentList "serve" -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $Root "data\ollama.log") -RedirectStandardError (Join-Path $Root "data\ollama.err.log")
      for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        $state = (& $PyBin -m learnanything.preflight) | ConvertFrom-Json
        if ($state.reachable) { break }
      }
    }
  }
  if (-not $state.reachable) {
    Say "No local AI runtime is running."
    Note $state.detail
    Note "Install Ollama (winget install --scope user Ollama.Ollama) and run start.cmd again."
    Note "Or try the interface now with the built-in demo model:  start.cmd --demo"
    exit 1
  }
  $missing = @($state.pull)
  if ($missing.Count -gt 0) {
    Note ("Extra models not installed (MathBuzz does not need them, so none are downloaded): " + ($missing -join " "))
  }
}

# ---- MathBuzz hint model: a small local model picked by RAM, downloaded automatically ---------
if (-not $Demo) {
  $RamGb = [math]::Floor((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
  if ($RamGb -lt 4) {
    # too little memory for any model: no download, built-in hints only
    Note "This computer has $RamGb GB of RAM, so MathBuzz will use built-in hints to protect this computer."
    $env:MATHBUZZ_AI = "off"
  } elseif (Get-Command ollama -ErrorAction SilentlyContinue) {
    if ($RamGb -ge 8) { $HintModel = "qwen3:1.7b" } else { $HintModel = "qwen3:0.6b" }
    $installed = ollama list 2>$null | ForEach-Object { ($_ -split '\s+')[0] }
    if ($installed -notcontains $HintModel) {
      Say "Downloading the MathBuzz hint model ($HintModel, $RamGb GB RAM)..."
      ollama pull $HintModel
      if ($LASTEXITCODE -ne 0) { Note "Could not download $HintModel; hints fall back to built-in ones." }
    }
    if (-not $env:MATHBUZZ_HINT_MODEL) { $env:MATHBUZZ_HINT_MODEL = $HintModel }
  }
}

# ---- 4. Run ----------------------------------------------------------------------------------
Say "Starting MathBuzz..."
try {
  & (Join-Path $Venv "Scripts\learn-anything.exe") @AppArgs
} finally {
  if ($Started -and -not $Started.HasExited) { Stop-Process -Id $Started.Id -ErrorAction SilentlyContinue }
}
