# MathBuzz for Windows PowerShell, the same steps as ./start.
#
#   .\start.cmd              set up (first run), start Ollama if needed, run the app, open the browser
#   .\start.cmd --demo       run with a built-in stand-in model (no AI runtime needed)
#   .\start.cmd --no-browser do not open a browser tab
#   .\start.cmd --no-setup   skip installing anything (Python/uv, Node.js, Ollama) and the first run setup
#   .\start.cmd --check      print which prerequisites are missing and exit (installs nothing)
#   .\start.cmd --test       run the automated tests
#   .\start.cmd --get-voice [phonon|pocket|kokoro]   install a local natural voice
#
# Everything stays in this folder: .venv\ (Python packages), data\ (your spaces and files).
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$Root = $PSScriptRoot

$Demo = $false; $Pull = $false; $Test = $false; $Voice = $false; $NoSetup = $false; $Check = $false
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
      "--check" { $Check = $true }
      "-h" { Get-Content $PSCommandPath -TotalCount 13; exit 0 }
      "--help" { Get-Content $PSCommandPath -TotalCount 13; exit 0 }
      default { $AppArgs += $a }
    }
  }
}

function Say($text) { Write-Host $text -ForegroundColor White }
function Note($text) { Write-Host "  $text" }
function Die($text) { Write-Host $text -ForegroundColor Red; exit 1 }

# ---- 0. Prerequisites ------------------------------------------------------------------------
# Nothing needs to be installed up front: detect what is missing, print it, then install it with winget
# (choco as a fallback). A failed install prints the manual command and we carry on where we can
# (no Ollama = built-in hints; no Node = fine when web\dist is prebuilt; no Python = we must stop later).
function Have($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }
# A fresh install is not on this window's PATH yet: re-read Machine+User PATH and keep uv's folder
function Refresh-Path {
  $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
  $user = [Environment]::GetEnvironmentVariable("Path", "User")
  $env:Path = "$user;$machine;$env:USERPROFILE\.local\bin;$env:LOCALAPPDATA\Programs\Ollama;$env:Path"
}
function Install-Pkg($wingetId, $chocoName) {
  if (Have "winget") {
    winget install -e --id $wingetId --accept-source-agreements --accept-package-agreements | Out-Host   # Out-Host keeps installer output out of the return value
  } elseif ((Have "choco") -and $chocoName) {
    choco install -y $chocoName | Out-Host
  } else {
    return $false
  }
  Refresh-Path
  return $true
}
function Node-Ok {
  if (-not ((Have "node") -and (Have "npm"))) { return $false }
  $v = (& node -p "process.versions.node.split('.')[0]") 2>$null
  return ([int]$v -ge 20)
}
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
$localOllamaExe = Join-Path $Root "data\runtimes\ollama\ollama.exe"
if (Test-Path $localOllamaExe) { $env:Path = (Split-Path $localOllamaExe) + ";$env:Path" }

# Node is only needed to build the web interface; a prebuilt web\dist usually makes it unnecessary.
$NeedNode = -not (Test-Path (Join-Path $Root "web\dist\index.html"))
$Needs = @("Python 3.11+ (via uv)"); $MissingItems = @()
if (-not (Have "uv")) { $MissingItems += "Python 3.11+ (via uv)" }
if ($NeedNode) { $Needs += "Node.js 20+"; if (-not (Node-Ok)) { $MissingItems += "Node.js 20+" } }
if (-not $Demo) {
  $Needs += "Ollama"
  if (-not (Have "ollama") -and -not (Test-Path $localOllamaExe)) { $MissingItems += "Ollama" }
}
if ($MissingItems.Count -gt 0) {
  Say ("MathBuzz needs: " + ($Needs -join ", ") + " - missing: " + ($MissingItems -join ", "))
} else {
  Say ("MathBuzz needs: " + ($Needs -join ", ") + " - missing: nothing, all present")
}
if ($Check) { exit 0 }   # dry run: report only

if ((-not $NoSetup) -and ($MissingItems.Count -gt 0)) {
  if ($MissingItems -contains "Python 3.11+ (via uv)") {
    # uv gives us Python too: 'uv sync' downloads a managed Python when none is installed
    Say "Installing uv (it provides Python)..."
    try {
      powershell -NoProfile -ExecutionPolicy Bypass -c "irm https://astral.sh/uv/install.ps1 | iex"
      $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
    } catch { }
    if (-not (Have "uv")) { Note "Could not install uv. Run: powershell -c `"irm https://astral.sh/uv/install.ps1 | iex`"   (or install Python 3.11+ yourself)" }
  }
  if ($MissingItems -contains "Node.js 20+") {
    Say "Installing Node.js..."
    $ok = Install-Pkg "OpenJS.NodeJS.LTS" "nodejs-lts"
    if ((-not $ok) -or (-not (Node-Ok))) { Note "Could not install Node.js. Run: winget install -e --id OpenJS.NodeJS.LTS   (or: choco install -y nodejs-lts)" }
  }
  if ($MissingItems -contains "Ollama") {
    Say "Installing Ollama..."
    $ok = Install-Pkg "Ollama.Ollama" "ollama"
    # winget can exit non-zero for "already installed", so check for the files too
    if ((-not $ok) -or ((-not (Have "ollama")) -and (-not (Test-Path (Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"))))) {
      Note "Could not install Ollama. Run: winget install -e --id Ollama.Ollama   (or https://ollama.com/download). MathBuzz will use built-in hints."
    }
  }
}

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

# ---- maths tools: installed automatically, no prompts, a failure never stops the start ----------
# Only the maths tool set (backend/learnanything/tools/mathset.py); installed ones are skipped. Under 8 GB of
# memory the heavy ones (Manim, Blender, Whisper) are left out.
if ((-not $Demo) -and (-not $NoSetup) -and (-not $Voice) -and (-not $Test)) {
  Say "Checking the maths tools (installs what is missing; the first time can take a few minutes)..."
  try {
    & $PyBin -m learnanything.install --tools maths --yes
  } catch {
    Note "Some maths tools could not be installed; the app still works."
  }
  $global:LASTEXITCODE = 0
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
# Ollama is installed in step 0 now; this just marks the first run done. Skipped with -Demo and -NoSetup.
$Marker = Join-Path $Root "data\setup-done.json"
if ((-not $Demo) -and (-not $NoSetup) -and (-not (Test-Path $Marker))) {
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
  # true when Ollama was already running before this script, so the limits set below are not applied to it
  $alreadyUp = [bool]($state.reachable -and $state.provider -eq "ollama")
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
  # Ollama was already running, so the memory limits above did not reach it
  if ($alreadyUp) {
    Note "Ollama was already running, so MathBuzz's memory limits (one model at a time, one request at a time) are not applied."
    Note "Quit Ollama from the system tray and run start again. Or run 'setx OLLAMA_MAX_LOADED_MODELS 1' and 'setx OLLAMA_NUM_PARALLEL 1', then restart Ollama."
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
