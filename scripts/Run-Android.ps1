[CmdletBinding()]
param(
    [string]$Avd = 'Medium_Phone',
    [ValidateRange(1, 65535)]
    [int]$ApiPort = 8080
)

$ErrorActionPreference = 'Stop'
$sdk = $env:ANDROID_HOME
if (!$sdk) { $sdk = Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
$adb = Join-Path $sdk 'platform-tools\adb.exe'
$emulator = Join-Path $sdk 'emulator\emulator.exe'
if (!(Test-Path -LiteralPath $adb) -or !(Test-Path -LiteralPath $emulator)) {
    throw 'Set ANDROID_HOME to the SDK folder containing platform-tools and emulator.'
}
if ($Avd -notin (& $emulator -list-avds)) {
    throw "Android virtual device '$Avd' does not exist. Use -Avd with a name from flutter emulators."
}

function Find-AvdDevice {
    foreach ($line in (& $adb devices)) {
        if ($line -match '^(emulator-\d+)\s+(\S+)') {
            $serial = $Matches[1]
            $status = $Matches[2]
            $name = & $adb -s $serial emu avd name 2>$null | Select-Object -First 1
            if ($name -eq $Avd) {
                return @{ Serial = $serial; Status = $status }
            }
        }
    }
}

$device = Find-AvdDevice
if (!$device) {
    Start-Process -FilePath $emulator -ArgumentList @('-avd', "`"$Avd`"", '-no-snapshot-load')
}
Write-Host "Waiting up to 3 minutes for Android on $Avd to finish booting."
$deadline = (Get-Date).AddMinutes(3)
do {
    $device = Find-AvdDevice
    if ($device.Status -eq 'device' -and (& $adb -s $device.Serial shell getprop sys.boot_completed 2>$null) -eq '1') {
        break
    }
    Start-Sleep -Seconds 2
} while ((Get-Date) -lt $deadline)

if (!$device -or $device.Status -ne 'device' -or (& $adb -s $device.Serial shell getprop sys.boot_completed 2>$null) -ne '1') {
    throw "Android did not finish booting on '$Avd'. Check its window or cold-boot it from Android Studio's Device Manager."
}

$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $projectRoot 'mobile')
try {
    flutter run -d $device.Serial --device-timeout 30 "--dart-define=PLATERA_API_BASE_URL=http://10.0.2.2:$ApiPort"
    $runExitCode = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $runExitCode
