param(
    [string]$InputApk = (Join-Path $PSScriptRoot "input\base.apk"),
    [string]$Keystore = (Join-Path $PSScriptRoot "local\release.keystore"),
    [string]$KeyAlias = "salt",
    [string]$OutputApk = (Join-Path $PSScriptRoot "artifacts\dai-music-player.apk"),
    [string]$BuildTools = (Join-Path $PSScriptRoot "tools\android-build-tools"),
    [string]$InputApkSha256 = "BA4B90FCA8FB532568E661F4C739B67F663940F1E9073B64EDB7499080E22196",
    [switch]$HideProUi
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$buildDir = Join-Path $root ".build"
$decodedDir = Join-Path $buildDir "decoded"
$unsignedApk = Join-Path $buildDir "unsigned.apk"
$alignedApk = Join-Path $buildDir "aligned.apk"
$certPem = Join-Path $buildDir "signing-cert.pem"

function Assert-FileExists {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path,
        [Parameter(Mandatory = $true)]
        [string]$Description
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "$Description not found: $Path"
    }
}

function Assert-Command {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name
    )

    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required command is not available on PATH: $Name"
    }
}

function Resolve-BuildPath {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    if ([System.IO.Path]::IsPathRooted($Path)) {
        return [System.IO.Path]::GetFullPath($Path)
    }
    return [System.IO.Path]::GetFullPath((Join-Path (Get-Location) $Path))
}

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments
    )

    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code $LASTEXITCODE`: $FilePath $($Arguments -join ' ')"
    }
}

$InputApk = Resolve-BuildPath -Path $InputApk
$Keystore = Resolve-BuildPath -Path $Keystore
$OutputApk = Resolve-BuildPath -Path $OutputApk
$BuildTools = Resolve-BuildPath -Path $BuildTools

Assert-FileExists -Path $InputApk -Description "Input APK"
Assert-FileExists -Path $Keystore -Description "Keystore"
Assert-FileExists -Path (Join-Path $BuildTools "zipalign.exe") -Description "zipalign"
Assert-FileExists -Path (Join-Path $BuildTools "apksigner.bat") -Description "apksigner"
Assert-Command -Name "apktool"
Assert-Command -Name "java"
Assert-Command -Name "keytool"
Assert-Command -Name "python"

$hadOriginalPassword = Test-Path Env:DAI_KEYSTORE_PASSWORD
$originalPassword = $env:DAI_KEYSTORE_PASSWORD
$password = $originalPassword
if ([string]::IsNullOrEmpty($password)) {
    $securePassword = Read-Host "Keystore password" -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
    try {
        $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
}

if ([string]::IsNullOrEmpty($password)) {
    throw "A keystore password is required"
}

New-Item -ItemType Directory -Force -Path $buildDir | Out-Null
$outputParent = Split-Path -Parent $OutputApk
if (-not [string]::IsNullOrEmpty($outputParent)) {
    New-Item -ItemType Directory -Force -Path $outputParent | Out-Null
}

$actualInputHash = (Get-FileHash -LiteralPath $InputApk -Algorithm SHA256).Hash
if ($actualInputHash -ne $InputApkSha256.ToUpperInvariant()) {
    throw "Input APK SHA-256 mismatch. Expected $($InputApkSha256.ToUpperInvariant()), got $actualInputHash"
}
Write-Host "Input SHA256=$actualInputHash"

if (Test-Path -LiteralPath $decodedDir) {
    Remove-Item -LiteralPath $decodedDir -Recurse -Force
}

Write-Host "==> Decode input APK"
Invoke-Checked -FilePath "apktool" -Arguments @("d", $InputApk, "-o", $decodedDir, "-f")

Write-Host "==> Export signing certificate"
$env:DAI_KEYSTORE_PASSWORD = $password
try {
    Invoke-Checked -FilePath "keytool" -Arguments @(
        "-exportcert",
        "-rfc",
        "-keystore", $Keystore,
        "-alias", $KeyAlias,
        "-storepass:env", "DAI_KEYSTORE_PASSWORD",
        "-file", $certPem
    )

    Write-Host "==> Patch native signature hash"
    $nativeLibrary = Join-Path $decodedDir "lib\arm64-v8a\libexp82464.so"
    Assert-FileExists -Path $nativeLibrary -Description "Native signature library"
    Invoke-Checked -FilePath "python" -Arguments @(
        (Join-Path $root "scripts\patch_native.py"),
        $nativeLibrary,
        $certPem
    )

    Write-Host "==> Patch local Pro entitlement"
    Invoke-Checked -FilePath "python" -Arguments @(
        (Join-Path $root "scripts\patch_pro_entitlement.py"),
        $decodedDir
    )

    if ($HideProUi) {
        Write-Host "==> Hide Pro purchase UI"
        Invoke-Checked -FilePath "python" -Arguments @(
            (Join-Path $root "scripts\patch_pro_ui.py"),
            $decodedDir
        )
    }

    Write-Host "==> Build APK"
    Invoke-Checked -FilePath "apktool" -Arguments @("b", $decodedDir, "-o", $unsignedApk)

    Write-Host "==> Align APK"
    Invoke-Checked -FilePath (Join-Path $BuildTools "zipalign.exe") -Arguments @(
        "-p", "-f", "4", $unsignedApk, $alignedApk
    )

    Write-Host "==> Sign APK"
    Invoke-Checked -FilePath (Join-Path $BuildTools "apksigner.bat") -Arguments @(
        "sign",
        "--ks", $Keystore,
        "--ks-key-alias", $KeyAlias,
        "--ks-pass", "env:DAI_KEYSTORE_PASSWORD",
        "--key-pass", "env:DAI_KEYSTORE_PASSWORD",
        "--v1-signing-enabled", "true",
        "--v2-signing-enabled", "true",
        "--v3-signing-enabled", "true",
        "--out", $OutputApk,
        $alignedApk
    )

    Write-Host "==> Verify APK"
    Invoke-Checked -FilePath (Join-Path $BuildTools "apksigner.bat") -Arguments @(
        "verify",
        "--min-sdk-version", "21",
        "--max-sdk-version", "36",
        "--verbose",
        $OutputApk
    )
    Invoke-Checked -FilePath (Join-Path $BuildTools "zipalign.exe") -Arguments @(
        "-c", "-v", "4", $OutputApk
    )
}
finally {
    if ($hadOriginalPassword) {
        $env:DAI_KEYSTORE_PASSWORD = $originalPassword
    }
    else {
        Remove-Item Env:DAI_KEYSTORE_PASSWORD -ErrorAction SilentlyContinue
    }
}

Write-Host "==> Output"
$hash = Get-FileHash -LiteralPath $OutputApk -Algorithm SHA256
Write-Host "$OutputApk"
Write-Host "SHA256=$($hash.Hash)"
exit 0
