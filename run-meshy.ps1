param(
    [switch]$NoKey,
    [switch]$CheckAccount,
    [switch]$ReplaceKey,
    [string]$Java
)

$ErrorActionPreference = 'Stop'
if ($NoKey -and ($CheckAccount -or $ReplaceKey)) {
    throw 'Режим без ключа нельзя сочетать с проверкой аккаунта или заменой ключа.'
}

function Get-SloyMeshyKey {
    $profileFolder = [Environment]::GetFolderPath([Environment+SpecialFolder]::LocalApplicationData)
    if (-not $profileFolder) { throw 'Не удалось определить локальную папку профиля Windows.' }
    $directory = Join-Path $profileFolder 'Sloy'
    $keyFile = Join-Path $directory 'meshy-key.dpapi'
    if (-not $ReplaceKey -and (Test-Path -LiteralPath $keyFile -PathType Leaf)) {
        try {
            return (Get-Content -LiteralPath $keyFile -Raw | ConvertTo-SecureString)
        } catch {
            throw 'Windows не смогла прочитать сохранённый ключ. Запустите .\run-meshy.ps1 -ReplaceKey.'
        }
    }

    $inputKey = Read-Host 'Ключ Meshy API (сохранится в профиле Windows)' -AsSecureString
    try {
        if ($inputKey.Length -eq 0) { throw 'Введите непустой ключ Meshy API.' }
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
function Get-MeshyInfo([string]$Path, [string]$Key) {
    try {
        return Invoke-RestMethod -Uri "https://api.meshy.ai$Path" -Method Get -UseBasicParsing `
            -Headers @{ Authorization = "Bearer $Key" } -MaximumRedirection 0 -TimeoutSec 10
    } catch {
        $response = $_.Exception.Response
        if ($response) {
            Write-Warning "Meshy $Path ответил HTTP $([int]$response.StatusCode)."
        } else {
            Write-Warning "Meshy $Path не ответил на запрос."
        }
    }
}
$jar = 'target/live/sloy-site-0.1.0.jar'
if (-not $CheckAccount -and -not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $jar) -PathType Leaf)) {
    throw "Соберите JAR командой: mvn '-Dsloy.build.directory=target/live' package"
}

if (-not $Java -and -not $CheckAccount) {
    $bundledJava = 'C:/Program Files/Eclipse Adoptium/jdk-21.0.10.7-hotspot/bin/java.exe'
    if ($env:JAVA_HOME -and (Test-Path -LiteralPath (Join-Path $env:JAVA_HOME 'bin/java.exe'))) {
        $Java = Join-Path $env:JAVA_HOME 'bin/java.exe'
    } elseif (Test-Path -LiteralPath $bundledJava) {
        $Java = $bundledJava
    } else {
        $Java = (Get-Command java.exe -CommandType Application).Source
    }
}

$start = New-Object System.Diagnostics.ProcessStartInfo
if ($Java) { $start.FileName = $Java }
$start.WorkingDirectory = $PSScriptRoot
$start.UseShellExecute = $false
$enabled = if ($NoKey) { 'false' } else { 'true' }
$start.Arguments = "-jar $jar --server.address=127.0.0.1 --server.port=8081 --sloy.meshy.enabled=$enabled"
$start.EnvironmentVariables.Remove('MESHY_API_KEY')
$start.EnvironmentVariables.Remove('MESHY_API_KEY_FILE')

$server = $null
try {
    if (-not $NoKey) {
        $secret = Get-SloyMeshyKey
        $buffer = [IntPtr]::Zero
        try {
            if ($secret.Length -eq 0) { throw 'Введите непустой ключ Meshy API.' }
            $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
            $start.EnvironmentVariables['MESHY_API_KEY'] = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer)
        } finally {
            if ($buffer -ne [IntPtr]::Zero) {
                [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer)
            }
            $secret.Dispose()
        }
    }
    if ($CheckAccount) {
        $key = $start.EnvironmentVariables['MESHY_API_KEY']
        try {
            $balance = Get-MeshyInfo '/openapi/v2/balance' $key
            if ($null -ne $balance.balance) {
                Write-Host "Доступно кредитов: $([long]$balance.balance)"
            }
            $account = Get-MeshyInfo '/openapi/oauth/userinfo' $key
            if ($account.plan -match '^[A-Za-z0-9_-]{1,40}$') {
                Write-Host "Тариф: $($account.plan)"
            }
        } finally {
            Remove-Variable key -ErrorAction SilentlyContinue
        }
        return
    }
    Write-Host 'Слой: http://127.0.0.1:8081/photo/meshy'
    $server = [System.Diagnostics.Process]::Start($start)
} finally {
    $start.EnvironmentVariables.Remove('MESHY_API_KEY')
}

try {
    $server.WaitForExit()
    exit $server.ExitCode
} finally {
    if (-not $server.HasExited) { $server.Kill() }
    $server.Dispose()
}
