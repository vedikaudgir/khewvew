param(
    [string]$Version,
    [string]$Python = "",
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $repositoryRoot

if (-not $Python) {
    $venvPython = Join-Path $repositoryRoot ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPython) {
        $Python = $venvPython
    } else {
        $Python = (Get-Command python -ErrorAction Stop).Source
    }
}
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python executable not found: $Python"
}

$projectMetadata = Get-Content (Join-Path $repositoryRoot "pyproject.toml") -Raw
if ($projectMetadata -notmatch '(?m)^version\s*=\s*"(?<version>\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)"') {
    throw "Could not read the semantic version from pyproject.toml."
}
$projectVersion = $Matches.version
if (-not $Version) {
    $Version = $projectVersion
}
if ($Version -notmatch '^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$') {
    throw "Version '$Version' is not a semantic version."
}
if ($Version -ne $projectVersion) {
    throw "Requested version $Version does not match pyproject.toml version $projectVersion."
}

function Find-InnoSetupCompiler {
    $command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }

    $compilerPaths = @(
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    )
    foreach ($compilerPath in $compilerPaths) {
        if ($compilerPath -and (Test-Path -LiteralPath $compilerPath)) {
            return $compilerPath
        }
    }
    return $null
}

$innoCompiler = Find-InnoSetupCompiler
if (-not $SkipInstaller -and -not $innoCompiler) {
    throw "Inno Setup 6 is required to build the installer. Install it or pass -SkipInstaller to build/test only the app."
}

Write-Host "Installing the declared packaging extra..."
& $Python -m pip install -e ".[packaging]"
if ($LASTEXITCODE -ne 0) { throw "Installing packaging dependencies failed." }

$iconDirectory = Join-Path $repositoryRoot "build\icons"
Write-Host "Generating Windows and macOS application icons..."
& $Python "tools\build_icons.py" --output-dir $iconDirectory
if ($LASTEXITCODE -ne 0) { throw "Generating application icons failed." }

$distDirectory = Join-Path $repositoryRoot "dist"
$workDirectory = Join-Path $repositoryRoot "build\pyinstaller"
$specDirectory = Join-Path $repositoryRoot "build\spec"
if (Test-Path -LiteralPath (Join-Path $distDirectory "KhewVew")) {
    Remove-Item -LiteralPath (Join-Path $distDirectory "KhewVew") -Recurse -Force
}
foreach ($temporaryDirectory in @($workDirectory, $specDirectory)) {
    if (Test-Path -LiteralPath $temporaryDirectory) {
        Remove-Item -LiteralPath $temporaryDirectory -Recurse -Force
    }
}

$pyinstallerArguments = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--windowed",
    "--onedir",
    "--name", "KhewVew",
    "--icon", (Join-Path $iconDirectory "KhewVew.ico"),
    "--paths", "src",
    "--distpath", $distDirectory,
    "--workpath", $workDirectory,
    "--specpath", $specDirectory,
    "--add-data", "$(Join-Path $repositoryRoot 'src\khewvew\assets\characters');khewvew\assets\characters",
    "--add-data", "$(Join-Path $repositoryRoot 'src\khewvew\assets\sprites');khewvew\assets\sprites",
    "--add-data", "$(Join-Path $repositoryRoot 'src\khewvew\assets\pets');khewvew\assets\pets",
    "--collect-all", "langgraph",
    "--hidden-import", "khewvew.platforms.windows",
    "--hidden-import", "win32api",
    "--hidden-import", "win32con",
    "--hidden-import", "win32gui",
    "--hidden-import", "win32process",
    "--hidden-import", "win32timezone",
    "src\khewvew\__main__.py"
)
Write-Host "Building KhewVew $Version with PyInstaller..."
& $Python @pyinstallerArguments
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$applicationExecutable = Join-Path $distDirectory "KhewVew\KhewVew.exe"
if (-not (Test-Path -LiteralPath $applicationExecutable)) {
    throw "PyInstaller did not create $applicationExecutable."
}

function Test-PackagedApplication([string]$ExecutablePath) {
    Write-Host "Starting the packaged app for a launch smoke test..."
    $originalPath = $env:PATH
    try {
        $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
        $process = Start-Process -FilePath $ExecutablePath -WorkingDirectory (Split-Path $ExecutablePath) -PassThru
    } finally {
        $env:PATH = $originalPath
    }
    Start-Sleep -Seconds 8
    $process.Refresh()
    if ($process.HasExited) {
        throw "Packaged KhewVew exited during startup (exit code $($process.ExitCode))."
    }
    Stop-Process -Id $process.Id -Force
    $process.WaitForExit(5000) | Out-Null
}

Test-PackagedApplication $applicationExecutable

if (-not $SkipInstaller) {
    $installerDirectory = Join-Path $distDirectory "installer"
    New-Item -ItemType Directory -Force -Path $installerDirectory | Out-Null
    $installerDefinition = Join-Path $repositoryRoot "installer\KhewVew.iss"
    Write-Host "Building the per-user Windows installer..."
    & $innoCompiler "/DAppVersion=$Version" "/DSourceRoot=$repositoryRoot" $installerDefinition
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }

    $installerPath = Join-Path $installerDirectory "KhewVew-Setup-$Version.exe"
    if (-not (Test-Path -LiteralPath $installerPath)) {
        throw "Inno Setup did not create $installerPath."
    }

    $installDirectory = Join-Path ([System.IO.Path]::GetTempPath()) ("KhewVew-Smoke-" + [guid]::NewGuid().ToString("N"))
    Write-Host "Testing installer installation and uninstallation..."
    $installerProcess = Start-Process -FilePath $installerPath -ArgumentList @(
        "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/DIR=$installDirectory"
    ) -Wait -PassThru
    if ($installerProcess.ExitCode -ne 0) {
        throw "The installer smoke test failed with exit code $($installerProcess.ExitCode)."
    }

    $installedExecutable = Join-Path $installDirectory "KhewVew.exe"
    if (-not (Test-Path -LiteralPath $installedExecutable)) {
        throw "The installer did not place KhewVew.exe in its target directory."
    }
    Test-PackagedApplication $installedExecutable

    $uninstaller = Join-Path $installDirectory "unins000.exe"
    if (-not (Test-Path -LiteralPath $uninstaller)) {
        throw "The installer did not create its uninstaller."
    }
    $uninstallProcess = Start-Process -FilePath $uninstaller -ArgumentList @(
        "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"
    ) -Wait -PassThru
    if ($uninstallProcess.ExitCode -ne 0) {
        throw "The uninstaller smoke test failed with exit code $($uninstallProcess.ExitCode)."
    }
    if (Test-Path -LiteralPath $installedExecutable) {
        throw "The uninstaller left the application executable behind."
    }
    Write-Host "Verified installer: $installerPath"
} else {
    Write-Warning "Installer creation skipped; no downloadable installer was produced."
}

Write-Host "Build and packaged application smoke test completed for KhewVew $Version."
