# Construit ce que le site Vyron propose au téléchargement, dans fichiers\ :
#   Vyron-Installateur.exe        l'installateur de victory-DLSS4 (dernière version sur GitHub + le dossier du jeu),
#                                 avec le lanceur Vyron.exe dedans (construit par launcher\construire.ps1 du dépôt)
#   victory-server-windows.zip    le serveur à héberger (victory-server.exe, portable : tout PC x86-64 récent)
# et le site React (web\dist). Ensuite, publier-fichiers.py met les deux fichiers dans le stockage du site en ligne.
#
#   powershell -ExecutionPolicy Bypass -File construire.ps1
#   ... -Depot D:\victory-DLSS4   le dépôt victory-DLSS4 (par défaut : à côté de vyron-web)
#   ... -SansServeur        sans reconstruire victory-server (quelques minutes la première fois)
#   ... -SansSite           sans reconstruire le site
#   ... -Release            fait aussi release\victory-dlss4-windows.zip, à joindre à une release GitHub
#                           (les sources de HEAD + victory.exe construit pour tout PC avec AVX2 : long)
param(
    [string]$Depot = (Join-Path (Split-Path $PSScriptRoot -Parent) 'victory-DLSS4'),
    [switch]$SansServeur,
    [switch]$SansSite,
    [switch]$Release
)
$ErrorActionPreference = 'Stop'
$ici = $PSScriptRoot
$repo = (Resolve-Path $Depot).Path
if (-not (Test-Path (Join-Path $repo 'apps\victory-server'))) { throw "$repo n'est pas le dépôt victory-DLSS4 (pas d'apps\victory-server)." }
$fichiers = Join-Path $ici 'fichiers'
New-Item -ItemType Directory -Force $fichiers | Out-Null
Add-Type -AssemblyName PresentationCore, WindowsBase, PresentationFramework
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem

# 1. L'icône : le V de Vyron sur fond d'encre, bord violet → cyan (256 à 16 pixels, PNG dans l'ICO).
function Couleur([string]$hex) { [Windows.Media.ColorConverter]::ConvertFromString($hex) }
function Degrade([string[]]$hex, [double]$x1, [double]$y1, [double]$x2, [double]$y2) {
    $g = New-Object Windows.Media.LinearGradientBrush
    $g.StartPoint = New-Object Windows.Point($x1, $y1)
    $g.EndPoint = New-Object Windows.Point($x2, $y2)
    for ($i = 0; $i -lt $hex.Count; $i++) {
        $g.GradientStops.Add((New-Object Windows.Media.GradientStop((Couleur $hex[$i]), ($i / [Math]::Max(1, $hex.Count - 1)))))
    }
    $g
}
function Rendre([int]$Taille) {
    $v = New-Object Windows.Media.DrawingVisual
    $dc = $v.RenderOpen()
    $s = $Taille / 64.0
    $bord = [Math]::Max(1.0, 3 * $s)
    $cadre = New-Object Windows.Rect(($bord / 2), ($bord / 2), ($Taille - $bord), ($Taille - $bord))
    $dc.DrawRoundedRectangle((New-Object Windows.Media.SolidColorBrush(Couleur '#0A0816')),
        (New-Object Windows.Media.Pen((Degrade @('#A21CF0', '#19D3F2') 0 0 1 1), $bord)), $cadre, (13 * $s), (13 * $s))
    $dc.PushTransform((New-Object Windows.Media.TranslateTransform((8 * $s), (17 * $s))))
    $dc.PushTransform((New-Object Windows.Media.ScaleTransform((0.36 * $s), (0.36 * $s))))
    $dc.DrawGeometry((Degrade @('#FFFFFF', '#C9CCD6', '#7F8497') 0 0 0 1), $null, [Windows.Media.Geometry]::Parse('M1.7,14.2 L21.7,14.2 58.3,60 50,73.3 Z'))
    $dc.DrawGeometry((Degrade @('#B21CF2', '#4636E8', '#16D9F5') 1 0 0 1), $null, [Windows.Media.Geometry]::Parse('M50,76.7 L57.5,46.7 88.3,15 132.5,1.7 111.7,18.3 61.7,65 Z'))
    $dc.Pop(); $dc.Pop()
    $dc.Close()
    $rtb = New-Object Windows.Media.Imaging.RenderTargetBitmap($Taille, $Taille, 96, 96, [Windows.Media.PixelFormats]::Pbgra32)
    $rtb.Render($v)
    $png = New-Object Windows.Media.Imaging.PngBitmapEncoder
    $png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($rtb))
    $ms = New-Object IO.MemoryStream
    $png.Save($ms)
    return , $ms.ToArray()
}
$tailles = 256, 64, 48, 32, 24, 16
$images = foreach ($t in $tailles) { , (Rendre $t) }
$ico = Join-Path $ici 'installateur\icone.ico'
$ms = New-Object IO.MemoryStream
$w = New-Object IO.BinaryWriter($ms)
$w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$tailles.Count)
$decalage = 6 + 16 * $tailles.Count
for ($i = 0; $i -lt $tailles.Count; $i++) {
    $t = $tailles[$i]
    $w.Write([byte]($t % 256)); $w.Write([byte]($t % 256)); $w.Write([byte]0); $w.Write([byte]0)
    $w.Write([uint16]1); $w.Write([uint16]32)
    $w.Write([uint32]$images[$i].Length); $w.Write([uint32]$decalage)
    $decalage += $images[$i].Length
}
foreach ($octets in $images) { $w.Write($octets) }
$w.Flush()
[IO.File]::WriteAllBytes($ico, $ms.ToArray())
[IO.File]::WriteAllBytes((Join-Path $ici 'installateur\icone-apercu.png'), $images[0])
Write-Host "Icône : $ico"

# 2. Le lanceur Vyron.exe, construit dans le dépôt victory-DLSS4 par son launcher\construire.ps1 : l'installateur le
#    porte en lui et le pose dans l'installation (les exe ne vont jamais sur GitHub).
if (git -C $repo status --porcelain -- launcher) {
    Write-Warning "launcher\ a des changements pas commités dans $repo : Vyron.exe les prend."
}
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo 'launcher\construire.ps1')
if ($LASTEXITCODE -ne 0) { throw "La construction du lanceur Vyron a échoué (code $LASTEXITCODE)." }
$lanceur = Join-Path $repo 'Vyron.exe'
if (-not (Test-Path $lanceur)) { throw "Pas de $lanceur après launcher\construire.ps1." }

# 3. L'installateur (le csc de .NET Framework 4 et WPF sont dans Windows : rien à installer).
$net = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$csc = Join-Path $net 'csc.exe'
if (-not (Test-Path $csc)) { throw "Pas de $csc (.NET Framework 4)." }
$wpf = Join-Path $net 'WPF'
$exe = Join-Path $fichiers 'Vyron-Installateur.exe'
& $csc /nologo /target:winexe /optimize+ /codepage:65001 /platform:anycpu "/win32icon:$ico" `
    "/resource:$ico,Vyron.icone.ico" "/resource:$lanceur,Vyron.lanceur.exe" "/out:$exe" `
    "/reference:$wpf\PresentationFramework.dll" "/reference:$wpf\PresentationCore.dll" "/reference:$wpf\WindowsBase.dll" `
    "/reference:$net\System.Xaml.dll" "/reference:$net\System.Core.dll" "/reference:$net\Microsoft.CSharp.dll" `
    "/reference:$net\System.Windows.Forms.dll" "/reference:$net\System.Drawing.dll" "/reference:$net\System.Web.Extensions.dll" `
    "/reference:$net\System.IO.Compression.dll" "/reference:$net\System.IO.Compression.FileSystem.dll" `
    (Join-Path $ici 'installateur\VyronInstallateur.cs')
if ($LASTEXITCODE -ne 0) { throw "La compilation de l'installateur a échoué (code $LASTEXITCODE)." }
Write-Host "Construit : $exe"

# 4. Le serveur, construit pour tout PC x86-64 récent (pas « target-cpu=native » comme la couche de ce PC), dans
#    un dossier à part pour ne pas défaire la construction de la couche.
if (-not $SansServeur) {
    $cible = Join-Path $repo 'target\vyron-portable'
    $env:CARGO_TARGET_DIR = $cible
    $env:RUSTFLAGS = '-C target-cpu=x86-64-v2'
    try {
        Push-Location $repo
        cargo build --release --locked -p victory-server
        if ($LASTEXITCODE -ne 0) { throw "La construction de victory-server a échoué (code $LASTEXITCODE)." }
    } finally {
        Pop-Location
        Remove-Item Env:CARGO_TARGET_DIR, Env:RUSTFLAGS -ErrorAction SilentlyContinue
    }
    $zip = Join-Path $fichiers 'victory-server-windows.zip'
    if (Test-Path $zip) { Remove-Item $zip -Force }
    $z = [IO.Compression.ZipFile]::Open($zip, [IO.Compression.ZipArchiveMode]::Create)
    try {
        [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, (Join-Path $cible 'release\victory-server.exe'), 'victory-server\victory-server.exe')
        [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, (Join-Path $repo 'LISEZMOI-MULTIJOUEUR.md'), 'victory-server\LISEZMOI-MULTIJOUEUR.md')
        [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, (Join-Path $ici 'serveur\LISEZMOI-SERVEUR.txt'), 'victory-server\LISEZMOI-SERVEUR.txt')
    } finally { $z.Dispose() }
    Write-Host "Construit : $zip"
}

# 5. Le site.
if (-not $SansSite) {
    Push-Location (Join-Path $ici 'web')
    try {
        if (-not (Test-Path 'node_modules')) { npm install --no-fund --no-audit; if ($LASTEXITCODE -ne 0) { throw 'npm install a échoué.' } }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'La construction du site a échoué.' }
    } finally { Pop-Location }
    Write-Host "Construit : $(Join-Path $ici 'web\dist')"
}

# 6. Le zip d'une release GitHub : ce que l'installateur prend en priorité (pas besoin de Rust chez le joueur).
#    Tout vient de HEAD : les sources (git archive) et victory.exe, construit dans une copie à part (git worktree),
#    pas dans le dossier de travail et ses changements pas commités.
if ($Release) {
    Push-Location $repo
    $copie = Join-Path ([IO.Path]::GetTempPath()) ('vyron-release-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
    try {
        if (git status --porcelain --untracked-files=no) {
            Write-Warning 'Des fichiers suivis ont des changements pas commités : la release prend HEAD, sans eux.'
        }
        $sortie = Join-Path $ici 'release'
        New-Item -ItemType Directory -Force $sortie | Out-Null
        $zip = Join-Path $sortie 'victory-dlss4-windows.zip'
        if (Test-Path $zip) { Remove-Item $zip -Force }
        git archive --format=zip --prefix=victory-DLSS4/ -o $zip HEAD
        if ($LASTEXITCODE -ne 0) { throw 'git archive a échoué.' }
        git worktree add --detach $copie HEAD
        if ($LASTEXITCODE -ne 0) { throw 'git worktree add a échoué.' }
        # La couche pour tout PC avec AVX2 (le minimum de VIctory), pas seulement celui qui construit.
        $cible = Join-Path $repo 'target\vyron-release'
        $env:CARGO_TARGET_DIR = $cible
        $env:RUSTFLAGS = '-C target-cpu=x86-64-v3'
        try {
            Push-Location $copie
            cargo build --release --locked -p victory
            if ($LASTEXITCODE -ne 0) { throw "La construction de victory a échoué (code $LASTEXITCODE)." }
        } finally {
            Pop-Location
            Remove-Item Env:CARGO_TARGET_DIR, Env:RUSTFLAGS -ErrorAction SilentlyContinue
        }
        $z = [IO.Compression.ZipFile]::Open($zip, [IO.Compression.ZipArchiveMode]::Update)
        try {
            [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, (Join-Path $cible 'release\victory.exe'), 'victory-DLSS4/target/release/victory.exe')
        } finally { $z.Dispose() }
        Write-Host "Construit : $zip ($(git rev-parse --short HEAD))"
        Write-Host 'Joins-le à une nouvelle release sur https://github.com/kezuk-dev/victory-DLSS4/releases/new :'
        Write-Host "l'installateur Vyron prendra ce zip (son nom contient « windows »)."
    } finally {
        if (Test-Path $copie) { git worktree remove --force $copie }
        Pop-Location
    }
}
