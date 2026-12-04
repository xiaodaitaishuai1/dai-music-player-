# Dai Music Player APK Builder

This repository contains the reproducible patching and build scripts used to create the local Dai Music Player build. The release APK is tracked here; the original input APK, signing material, and Android build-tools are intentionally excluded from Git.

The tracked release APK is `artifacts/dai-music-player.apk`. Its SHA-256 is:

```text
3CABD45141AF132519F667A794251C9FFBAFD0EA203B169EDE69DF485B1D96CD
```

## Requirements

- Windows PowerShell 7 or Windows PowerShell 5.1
- Python 3.9+
- JDK 17
- Apktool 2.7+
- Android build-tools containing `zipalign` and `apksigner`

The default local layout is:

```text
input/base.apk
local/release.keystore
local/my_cert.pem
tools/android-build-tools/
artifacts/
```

All of these paths are ignored by Git.

The expected SHA-256 for `input/base.apk` is:

```text
BA4B90FCA8FB532568E661F4C739B67F663940F1E9073B64EDB7499080E22196
```

The build checks this digest before decoding. Override `-InputApkSha256` only when intentionally building from a different, compatible base APK.

## Build

Set the keystore password in the current shell, then run:

```powershell
$env:DAI_KEYSTORE_PASSWORD = "your-password"
.\build.ps1 -HideProUi
```

The default output is `artifacts/dai-music-player.apk`. If the environment variable is not set, the script prompts for the password without echoing it.

Custom paths are supported:

```powershell
.\build.ps1 `
  -InputApk "D:\apps\base.apk" `
  -Keystore "D:\keys\release.keystore" `
  -KeyAlias "salt" `
  -OutputApk "D:\output\dai-music-player.apk" `
  -HideProUi
```

Relative paths are resolved from the current working directory.

The build performs these steps:

1. Decode the input APK into `.build/decoded`.
2. Export the signing certificate from the keystore.
3. Patch the native signing-certificate hash.
4. Keep the local Pro entitlement enabled.
5. Optionally hide the Pro purchase and settings UI.
6. Build, align, sign, and verify the APK.
7. Print the output path and SHA-256 digest.

## Security

Never commit the input APK, keystore, certificate, password, or Android build-tools. The release APK in `artifacts/` is tracked. The signing password is read only from `DAI_KEYSTORE_PASSWORD` and is passed to signing tools through the process environment.

The scripts modify a locally supplied APK. The caller is responsible for having permission to modify and redistribute the resulting artifact and for complying with the original application's license and terms.
