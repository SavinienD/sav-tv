# Reconstruit les APK Sav TV Android TV (signés) + lint, puis les copie dans android\ :
#   SavTV-androidtv-<version>.apk         flavor « perso »  (télés de Savinien, serveur par défaut 192.168.1.20:8899)
#   SavTV-androidtv-public-<version>.apk  flavor « public » (version distribuée : aucune adresse perso, recherche sur le réseau)
# Usage : powershell -ExecutionPolicy Bypass -File android\build.ps1
$ErrorActionPreference = 'Stop'
$env:JAVA_HOME = "$env:LOCALAPPDATA\jdk17\jdk-17.0.21.1+2"
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
# mêmes options que org.gradle.jvmargs : la compilation tourne dans ce processus (pas de démon à lancer, qui expire quand le PC est chargé)
$env:GRADLE_OPTS = '-Xmx1280m -Dfile.encoding=UTF-8'
$g = "$env:LOCALAPPDATA\savtv-android-tools\gradle-8.11.1\bin\gradle.bat"
if (-not (Test-Path $g)) { $g = Join-Path $PSScriptRoot 'gradlew.bat' }   # sinon le wrapper télécharge Gradle 8.11.1
Push-Location $PSScriptRoot
try {
    & $g --no-daemon --console=plain assembleRelease lintPersoRelease lintPublicRelease
    if ($LASTEXITCODE) { throw "échec de la compilation ($LASTEXITCODE)" }
    $v = (Select-String -Path 'app\build.gradle' -Pattern 'versionName "(.+)"').Matches[0].Groups[1].Value
    $out = "$env:LOCALAPPDATA\savtv-android-build\app\outputs\apk"
    Copy-Item "$out\perso\release\app-perso-release.apk" (Join-Path $PSScriptRoot "SavTV-androidtv-$v.apk") -Force
    Copy-Item "$out\public\release\app-public-release.apk" (Join-Path $PSScriptRoot "SavTV-androidtv-public-$v.apk") -Force
    Write-Output "APK perso  : $(Join-Path $PSScriptRoot "SavTV-androidtv-$v.apk")"
    Write-Output "APK public : $(Join-Path $PSScriptRoot "SavTV-androidtv-public-$v.apk")"
} finally { Pop-Location }
