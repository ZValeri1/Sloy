param(
    [switch]$Start,
    [switch]$ReplaceKey,
    [switch]$NoPrompt
)

$ErrorActionPreference = 'Stop'
if ($NoPrompt -and $ReplaceKey) {
    throw 'Замену ключа нельзя сочетать с режимом без ввода.'
}

. (Join-Path $PSScriptRoot 'meshy-key-store.ps1')

$docker = (Get-Command docker.exe -CommandType Application).Source
$composeFile = Join-Path $PSScriptRoot 'compose.yaml'
if ($Start) {
    & $docker compose -p sloy-spring -f $composeFile up -d --no-recreate sloy
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось запустить контейнер «Слой».' }
}
$secret = Get-SloyMeshyKey -ReplaceKey:$ReplaceKey -NoPrompt:$NoPrompt

$buffer = [IntPtr]::Zero
$transfer = $null
try {
    if ($secret.Length -eq 0 -or $secret.Length -gt 4096) {
        throw 'Введите непустой ключ Meshy API.'
    }

    $processInfo = New-Object System.Diagnostics.ProcessStartInfo
    $processInfo.FileName = $docker
    $processInfo.WorkingDirectory = $PSScriptRoot
    $processInfo.Arguments = 'compose -p sloy-spring -f compose.yaml exec -T sloy sh /app/set-meshy-key.sh'
    $processInfo.UseShellExecute = $false
    $processInfo.RedirectStandardInput = $true
    $processInfo.EnvironmentVariables.Remove('MESHY_API_KEY')

    $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    for ($i = 0; $i -lt $secret.Length; $i++) {
        $character = [Runtime.InteropServices.Marshal]::ReadInt16($buffer, 2 * $i)
        if ($character -lt 33 -or $character -gt 126) {
            throw 'В ключе Meshy API обнаружен пробел или недопустимый символ.'
        }
    }

    $transfer = [System.Diagnostics.Process]::Start($processInfo)
    try {
        for ($i = 0; $i -lt $secret.Length; $i++) {
            $character = [Runtime.InteropServices.Marshal]::ReadInt16($buffer, 2 * $i)
            $transfer.StandardInput.BaseStream.WriteByte([byte]$character)
        }
    } finally {
        $transfer.StandardInput.Close()
    }

    $transfer.WaitForExit()
    if ($transfer.ExitCode -ne 0) { throw 'Не удалось настроить ключ. Проверьте, что контейнер sloy запущен.' }
    Write-Host 'Ключ принят. Обновите страницу «Фигурка по фото», чтобы включить режим Meshy.'
} finally {
    if ($buffer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer)
    }
    if ($transfer) { $transfer.Dispose() }
    $secret.Dispose()
}
