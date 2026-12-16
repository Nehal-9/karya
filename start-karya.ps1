[CmdletBinding()]
param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet('backend', 'frontend')]
    [string]$Component,

    [switch]$Setup
)

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Join-Path $PSScriptRoot $Component)

try {
    if ($Component -eq 'backend') {
        $python = (Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
        $packages = Join-Path (Get-Location).Path '.venv\Lib\site-packages'

        if ($Setup) {
            & $python -I -c "import runpy; runpy.run_module('pip', run_name='__main__', alter_sys=True)" install --upgrade --target $packages -r requirements.txt
            if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed.' }
        }

        if (!(Test-Path -LiteralPath (Join-Path $packages 'uvicorn') -PathType Container)) {
            throw 'Run the backend launcher with -Setup to install the dependencies.'
        }

        $env:DATABASE_URL = 'sqlite:///./karya.db'
        $runBackend = @'
import sys
from pathlib import Path

root = Path.cwd()
sys.path[:0] = [str(root), str(root / '.venv' / 'Lib' / 'site-packages')]

from alembic import command
from alembic.config import Config
import uvicorn

command.upgrade(Config('alembic.ini'), 'head')
uvicorn.run('main:app', host='127.0.0.1', port=8000)
'@
        & $python -I -c $runBackend
        if ($LASTEXITCODE -ne 0) { throw 'Backend startup failed.' }
        return
    }

    $node = (Get-Command node.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source

    if ($Setup) {
        $npmCli = Join-Path (Split-Path -Parent $node) 'node_modules\npm\bin\npm-cli.js'
        if (!(Test-Path -LiteralPath $npmCli -PathType Leaf)) {
            throw "Could not find the npm CLI next to Node.js at $npmCli."
        }
        & $node $npmCli ci
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    }

    $vite = 'node_modules\vite\bin\vite.js'
    if (!(Test-Path -LiteralPath $vite -PathType Leaf)) {
        throw 'Run the frontend launcher with -Setup to install the dependencies.'
    }

    $env:VITE_API_BASE_URL = 'http://127.0.0.1:8000'
    & $node $vite --host 127.0.0.1 --port 5000 --strictPort
    if ($LASTEXITCODE -ne 0) { throw 'Frontend startup failed.' }
}
finally {
    Pop-Location
}
