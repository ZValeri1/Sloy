function Get-SloyMeshyKey {
    param([switch]$ReplaceKey, [switch]$NoPrompt)
    $profileFolder = [Environment]::GetFolderPath([Environment+SpecialFolder]::LocalApplicationData)
    if (-not $profileFolder) { throw 'Не удалось определить локальную папку профиля Windows.' }
    $directory = Join-Path $profileFolder 'Sloy'
    $keyFile = Join-Path $directory 'meshy-key.dpapi'
    if (-not $ReplaceKey -and (Test-Path -LiteralPath $keyFile -PathType Leaf)) {
        try {
            return (Get-Content -LiteralPath $keyFile -Raw | ConvertTo-SecureString)
        } catch {
            throw 'Windows не смогла прочитать сохранённый ключ. Повторите запуск с параметром -ReplaceKey.'
        }
    }

    if ($NoPrompt) { throw 'В профиле Windows нет сохранённого ключа Meshy.' }

    $inputKey = Read-Host 'Ключ Meshy API (сохранится в профиле Windows)' -AsSecureString
    try {
        if ($inputKey.Length -eq 0 -or $inputKey.Length -gt 4096) {
            throw 'Введите непустой ключ Meshy API.'
        }
        $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($inputKey)
        try {
            for ($i = 0; $i -lt $inputKey.Length; $i++) {
                $character = [Runtime.InteropServices.Marshal]::ReadInt16($buffer, 2 * $i)
                if ($character -lt 33 -or $character -gt 126) {
                    throw 'В ключе Meshy API обнаружен пробел или недопустимый символ.'
                }
            }
        } finally {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer)
        }
        New-Item -ItemType Directory -Force -Path $directory | Out-Null
        $staged = Join-Path $directory ("meshy-" + [Guid]::NewGuid().ToString("N") + ".tmp")
        try {
            ConvertFrom-SecureString -SecureString $inputKey | Set-Content -LiteralPath $staged -Encoding Ascii -NoNewline
            if (Test-Path -LiteralPath $keyFile) {
                [IO.File]::Replace($staged, $keyFile, [NullString]::Value)
            } else {
                [IO.File]::Move($staged, $keyFile)
            }
        } finally {
            Remove-Item -LiteralPath $staged -Force -ErrorAction SilentlyContinue
        }
        return $inputKey
    } catch {
        $inputKey.Dispose()
        throw
    }
}
