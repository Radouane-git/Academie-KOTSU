# KOTSU : relier Pronote sur ce PC (0.48.0, essai). A lancer UNE fois dans PowerShell :
#   irm https://raw.githubusercontent.com/Radouane-git/Academie-KOTSU/main/windows/pronote.ps1 | iex
# Ensuite : raccourci "Relier Pronote" sur le bureau. Ne change rien aux identifiants de la synchro.
# Tout est dans %LOCALAPPDATA%\KidzHomeworks : pronote-lib (programmes), pronote-code (KOTSU), pronote.bin (cle chiffree par Windows).
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Dir = Join-Path $env:LOCALAPPDATA "KidzHomeworks"
try {
    $conf = Join-Path $Dir "config.json"
    if (-not (Test-Path $conf)) { throw "La synchro de KOTSU n'est pas installee sur ce PC." }
    $cfg = Get-Content $conf -Raw | ConvertFrom-Json
    $py = $cfg.PYTHON

    Write-Host "Preparation de KOTSU..." -ForegroundColor Cyan
    $zip = Join-Path $Dir "pronote-code.zip"
    Invoke-WebRequest "https://github.com/Radouane-git/Academie-KOTSU/archive/refs/heads/main.zip" -OutFile $zip -UseBasicParsing
    $code = Join-Path $Dir "pronote-code"
    if (Test-Path $code) { Remove-Item $code -Recurse -Force }
    Expand-Archive $zip -DestinationPath $code -Force
    Remove-Item $zip -Force
    $src = (Get-ChildItem $code -Directory | Select-Object -First 1).FullName

    $lib = Join-Path $Dir "pronote-lib"
    $fait = Join-Path $lib "kotsu-ok.txt"
    if (-not (Test-Path $fait)) {
        Write-Host "Installation des programmes de lecture (une seule fois, quelques minutes)..." -ForegroundColor Yellow
        if (Test-Path $lib) { Remove-Item $lib -Recurse -Force }
        $ErrorActionPreference = "Continue"
        & $py -m pip install --quiet --disable-pip-version-check --target $lib -r (Join-Path $src "scripts\requirements-pronote.txt")
        $rc = $LASTEXITCODE
        $ErrorActionPreference = "Stop"
        if ($rc -ne 0) { throw "L'installation n'a pas abouti. Verifiez la connexion internet, puis recommencez." }
        Set-Content -Path $fait -Value "0.48.0" -Encoding ASCII
    }

    # Le raccourci relance la derniere version de ce fichier
    $moi = Join-Path $Dir "pronote.ps1"
    Copy-Item (Join-Path $src "windows\pronote.ps1") $moi -Force
    $sh = New-Object -ComObject WScript.Shell
    $lnk = $sh.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "Relier Pronote.lnk"))
    $lnk.TargetPath = "powershell.exe"
    $lnk.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$moi`""
    $lnk.WorkingDirectory = $Dir
    $lnk.IconLocation = "shell32.dll,44"
    $lnk.Save()

    # Pour "Afficher dans KOTSU" : la cle de la base, dechiffree seulement pendant que la fenetre est ouverte
    $ss = ConvertTo-SecureString $cfg.SUPABASE_SERVICE_KEY
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($ss)
    try { $env:SUPABASE_SERVICE_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
    $env:SUPABASE_URL = $cfg.SUPABASE_URL
    $env:PYTHONUTF8 = "1"
    $ErrorActionPreference = "Continue"
    & $py (Join-Path $src "scripts\pronote_fenetre.py")
} catch {
    Write-Host ("ERREUR : " + $_.Exception.Message) -ForegroundColor Red
    Read-Host "Appuyez sur Entree pour fermer"
} finally {
    Remove-Item Env:SUPABASE_SERVICE_KEY -ErrorAction SilentlyContinue
}
