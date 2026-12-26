$ErrorActionPreference = 'Stop'
$secret = Read-Host 'Ключ Meshy API для контейнера «Слой»' -AsSecureString
$buffer = [IntPtr]::Zero
$transfer = $null
try {
    if ($secret.Length -eq 0 -or $secret.Length -gt 4096) {
        throw 'Введите непустой ключ Meshy API.'
    }

    $start = New-Object System.Diagnostics.ProcessStartInfo
    $start.FileName = (Get-Command docker.exe -CommandType Application).Source
    $start.WorkingDirectory = $PSScriptRoot
    $start.Arguments = 'compose -p sloy-spring -f compose.yaml exec -T sloy sh /app/set-meshy-key.sh'
    $start.UseShellExecute = $false
    $start.RedirectStandardInput = $true
    $start.EnvironmentVariables.Remove('MESHY_API_KEY')

    $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    for ($i = 0; $i -lt $secret.Length; $i++) {
        $character = [Runtime.InteropServices.Marshal]::ReadInt16($buffer, 2 * $i)
        if ($character -lt 33 -or $character -gt 126) {
            throw 'В ключе Meshy API обнаружен пробел или недопустимый символ.'
        }
    }

    $transfer = [System.Diagnostics.Process]::Start($start)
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
