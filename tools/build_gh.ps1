# Launch Rhino, run tools\rhino_build.py, then close Rhino. (ASCII only: Windows PowerShell 5.1)
#   powershell -ExecutionPolicy Bypass -File tools\build_gh.ps1 [-Mode all|test|gh|ghtest|plugin|plugintest]
#   all        = test + gh + ghtest + plugin, then plugintest in a second Rhino session
#   plugintest = copy build\plugin\rh8\*.gha into the Grasshopper Libraries folder for this run only,
#                build the example definition from the installed plugin, then remove the copy
#   entest     = check the English UI with the installed plugin (use with -Lang en)
#   -Lang      = ja (default) or en: the UI language of Kamikiri in this run (env KAMIKIRI_LANG)
param([string]$Mode = "all", [int]$Timeout = 600, [string]$Lang = "ja")

$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root "build\rhino_build.log"
if (-not (Test-Path (Join-Path $root "build"))) { New-Item -ItemType Directory (Join-Path $root "build") | Out-Null }

function Run-Rhino([string]$m) {
    if (Test-Path $log) { Remove-Item $log }
    $env:KAMIKIRI_ROOT = $root
    $env:KAMIKIRI_BUILD_MODE = $m
    $env:KAMIKIRI_LANG = $Lang
    $script = Join-Path $root "tools\rhino_build.py"
    $rhino = "C:\Program Files\Rhino 8\System\Rhino.exe"
    $p = Start-Process $rhino -ArgumentList "/nosplash", "/runscript=`"_-RunPythonScript `"`"$script`"`"`"" -PassThru
    $t0 = Get-Date
    while ($true) {
        Start-Sleep -Seconds 2
        if ((Test-Path $log) -and ((Get-Content $log -Encoding UTF8 -Tail 1) -eq "DONE")) { break }
        if ($p.HasExited) { Write-Output "Rhino exited before the script finished"; break }
        if (((Get-Date) - $t0).TotalSeconds -gt $Timeout) { Write-Output "timeout"; break }
    }
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force; Start-Sleep -Seconds 2 }
    if (Test-Path $log) { Get-Content $log -Encoding UTF8 }
}

function Run-PluginTest {
    $gha = Get-ChildItem (Join-Path $root "build\plugin") -Filter *.gha -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $gha) { Write-Output "plugin .gha not found: run -Mode plugin first"; return }
    # If Kamikiri is installed as a package, Grasshopper loads it first and ignores a copy in Libraries
    # (same component IDs). In that case update the installed package to this build and test it.
    $pkg = Join-Path $env:APPDATA "McNeel\Rhinoceros\packages\8.0\Kamikiri"
    # The plugin was named Styrene before; it has the same component IDs, so remove it and install Kamikiri instead.
    $old = Join-Path $env:APPDATA "McNeel\Rhinoceros\packages\8.0\Styrene"
    $replaceOld = Test-Path $old
    if ($replaceOld) {
        Write-Output "=== old package (Styrene) found: removing it and installing Kamikiri"
        Remove-Item -Recurse -Force $old
    }
    if ($replaceOld -or (Test-Path $pkg)) {
        Write-Output "=== installing this build as the package ($pkg)"
        Run-Rhino "pkginstall"
        $yak = Get-ChildItem (Join-Path $root "build\plugin") -Filter *.yak -Recurse | Select-Object -First 1
        $ver = $yak.BaseName -replace '^kamikiri-', '' -replace '-rh8-any$', ''
        Get-ChildItem $pkg -Directory | Where-Object { $_.Name -ne $ver } | ForEach-Object {
            Write-Output "remove old version folder: $($_.Name)"; Remove-Item -Recurse -Force $_.FullName }
        Write-Output "package versions: $((Get-ChildItem $pkg -Directory | ForEach-Object Name) -join ', ')"
        Write-Output "=== plugintest (installed package)"
        Run-Rhino "plugintest"
        return
    }
    $lib = Join-Path $env:APPDATA "Grasshopper\Libraries\KamikiriTest"
    New-Item -ItemType Directory -Force $lib | Out-Null
    Copy-Item $gha.FullName $lib -Force
    Write-Output "=== plugintest (temporary install: $lib)"
    try { Run-Rhino "plugintest" } finally { Remove-Item -Recurse -Force $lib -ErrorAction SilentlyContinue }
    if (Test-Path $lib) { Write-Output "WARNING: could not remove $lib" } else { Write-Output "temporary install removed" }
}

if ($Mode -eq "plugintest") { Run-PluginTest }
elseif ($Mode -eq "all") { Run-Rhino "all"; Run-PluginTest }
else { Run-Rhino $Mode }
