param([switch]$Desktop, [switch]$Uninstall)
$ErrorActionPreference = 'Stop'

$Dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Programs = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
$StartLnk = Join-Path $Programs 'Polvo.lnk'
$DeskLnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Polvo.lnk'

function Get-UserPathParts {
    $p = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not $p) { return @() }
    return @($p -split ';' | Where-Object { $_ })
}
function Set-UserPathParts($parts) {
    [Environment]::SetEnvironmentVariable('Path', ($parts -join ';'), 'User')
}
function Same-Dir($a, $b) { return $a.TrimEnd('\').ToLower() -eq $b.TrimEnd('\').ToLower() }

if ($Uninstall) {
    Remove-Item $StartLnk, $DeskLnk -ErrorAction SilentlyContinue
    Set-UserPathParts @(Get-UserPathParts | Where-Object { -not (Same-Dir $_ $Dir) })
    Write-Host "Polvo desinstalado. A pasta $Dir e as configurações em $env:APPDATA\Polvo foram mantidas."
    exit 0
}

function Find-Python {
    $probe = "import sys; print(sys.executable if sys.version_info >= (3, 8) else '')"
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try { $exe = & py -3 -c $probe 2>$null; if ($exe -and (Test-Path $exe)) { return $exe } } catch { }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        try { $exe = & python -c $probe 2>$null; if ($exe -and (Test-Path $exe)) { return $exe } } catch { }
    }
    return $null
}
$python = Find-Python
if (-not $python) {
    Write-Host 'Python 3.8+ não encontrado. Instale em https://www.python.org/downloads/ (marque "Add python.exe to PATH") e rode de novo.' -ForegroundColor Red
    exit 1
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host 'Git não encontrado. Instale o Git for Windows: https://git-scm.com/download/win' -ForegroundColor Red
    exit 1
}

$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'
if (-not (Test-Path $pythonw)) { $pythonw = $python }

$ws = New-Object -ComObject WScript.Shell
function New-PolvoShortcut($path) {
    $s = $ws.CreateShortcut($path)
    $s.TargetPath = $pythonw
    $s.Arguments = "`"$Dir\polvo.py`" --idle-exit 300"
    $s.WorkingDirectory = $env:USERPROFILE
    $s.IconLocation = "$Dir\web\polvo.ico,0"
    $s.Description = 'Cliente Git visual local (estilo GitKraken)'
    $s.Save()
}
New-Item -ItemType Directory -Force -Path $Programs | Out-Null
New-PolvoShortcut $StartLnk
if ($Desktop) { New-PolvoShortcut $DeskLnk }

$parts = Get-UserPathParts
if (-not ($parts | Where-Object { Same-Dir $_ $Dir })) { Set-UserPathParts ($parts + $Dir) }

Write-Host ''
Write-Host 'Pronto!' -ForegroundColor Green
Write-Host '  - Procure "Polvo" no Menu Iniciar.'
Write-Host '  - Ou, num terminal NOVO, dentro de um repositório:  polvo'
Write-Host "  (Python: $python)"
