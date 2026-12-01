$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoRoot ".venv\Scripts\python.exe"
$hadPreviousKey = Test-Path Env:NEWSAGENT_API_KEY
$previousKey = $env:NEWSAGENT_API_KEY
$secureKey = Read-Host "NewsAgent API key (input is masked)" -AsSecureString
$keyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)

try {
    $env:NEWSAGENT_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPointer)
    Push-Location $repoRoot
    try {
        & $python ".\examples\run_newsagent_demo.py"
        if ($LASTEXITCODE -ne 0) {
            throw "NewsAgent demo exited with code $LASTEXITCODE."
        }
    }
    finally {
        Pop-Location
    }
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPointer)
    if ($hadPreviousKey) {
        $env:NEWSAGENT_API_KEY = $previousKey
    }
    else {
        Remove-Item Env:NEWSAGENT_API_KEY -ErrorAction SilentlyContinue
    }
}
