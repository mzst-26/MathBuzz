# Learn Anything for Windows PowerShell, the same steps as ./start.
#
#   .\start.cmd              set up (first run), start Ollama if needed, run the app, open the browser
#   .\start.cmd --demo       run with a built-in stand-in model (no AI runtime needed)
#   .\start.cmd --pull       also download missing recommended models without asking
#   .\start.cmd --no-browser do not open a browser tab
#   .\start.cmd --no-setup   skip the first run setup (one voice, two models, light tools)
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
  ((Test-Path $Stamp) -and ((Get-Item "pyproject.toml").LastWriteTime -gt (Get-Item $Stamp).LastWriteTime))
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
# No data\setup-done.json yet: detect the system, show what will be installed and its size, install the starter
# set (Ollama, one natural voice, a small and a medium model, light tools) and preload the small model.
$Marker = Join-Path $Root "data\setup-done.json"
if ((-not $Demo) -and (-not $NoSetup) -and (-not (Test-Path $Marker))) {
  Say "First run: setting up this computer..."
  $setupArgs = @("--starter")
  if ($Pull) { $setupArgs += "--yes" }
  & $PyBin -m learnanything.install @setupArgs
  if ($LASTEXITCODE -ne 0) { Note "The setup did not finish. Install the rest later from Installs in the app, or run start.cmd again." }
}

# ---- 3. Local AI runtime (Ollama) ------------------------------------------------------------
$Started = $null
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
    Say ("Learn Anything needs these models: " + ($missing -join " "))
    $answer = "n"
    if ($Pull) { $answer = "y" } else { $answer = Read-Host "  Download them now with Ollama? [Y/n]"; if ($answer -eq "") { $answer = "y" } }
    if ($answer -match "^(y|yes)$") {
      foreach ($m in $missing) { Say "ollama pull $m"; ollama pull $m }
    } else {
      Note "Skipped. The app will start, but the tutor needs a model: ollama pull $($missing[0])"
    }
  }
}

# ---- MathBuzz hint model: a small local model picked by RAM, downloaded automatically ---------
if ((-not $Demo) -and (Get-Command ollama -ErrorAction SilentlyContinue)) {
  $RamGb = [math]::Floor((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
  if ($RamGb -ge 8) { $HintModel = "qwen3:1.7b" } else { $HintModel = "qwen3:0.6b" }
  $installed = ollama list 2>$null | ForEach-Object { ($_ -split '\s+')[0] }
  if ($installed -notcontains $HintModel) {
    Say "Downloading the MathBuzz hint model ($HintModel, $RamGb GB RAM)..."
    ollama pull $HintModel
    if ($LASTEXITCODE -ne 0) { Note "Could not download $HintModel; hints fall back to built-in ones." }
  }
  if (-not $env:MATHBUZZ_HINT_MODEL) { $env:MATHBUZZ_HINT_MODEL = $HintModel }
}

# ---- 4. Run ----------------------------------------------------------------------------------
Say "Starting Learn Anything..."
try {
  & (Join-Path $Venv "Scripts\learn-anything.exe") @AppArgs
} finally {
  if ($Started -and -not $Started.HasExited) { Stop-Process -Id $Started.Id -ErrorAction SilentlyContinue }
}
