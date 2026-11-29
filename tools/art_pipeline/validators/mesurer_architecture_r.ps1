param(
    [string]$Godot = 'C:/Godot/godot.EXE',
    [ValidateSet('Tout','Mesures','Captures')]
    [string]$Essai = 'Tout'
)

$ErrorActionPreference = 'Stop'
$dossier = 'docs/refonte_3d/previews_05b1r'
New-Item -ItemType Directory -Force -Path $dossier | Out-Null

function Lancer($nom, [string[]]$arguments, $mesures = 0) {
    $journal = "$dossier/$nom.log"
    $jeu = Start-Process $Godot -WindowStyle Normal -PassThru -ArgumentList (
        @('--path','.','--resolution','1152x720','--log-file',$journal) + $arguments)
    $chrono = [Diagnostics.Stopwatch]::StartNew()
    $pic = 0L
    while (-not $jeu.WaitForExit(300)) {
        $jeu.Refresh()
        $pic = [Math]::Max($pic,$jeu.WorkingSet64)
        if ($chrono.Elapsed.TotalSeconds -gt 115 -or
            ((Test-Path $journal) -and (Get-Item $journal).Length -gt 280000)) {
            $jeu.Kill()
            throw "Essai interrompu - $journal"
        }
    }
    $bilan = "RAM_MIO=$([Math]::Round($pic/1MB,2)) SORTIE=$($jeu.ExitCode)"
    Add-Content -LiteralPath $journal -Value $bilan
    if ($jeu.ExitCode -ne 0 -or (Select-String -Path $journal -Pattern 'SCRIPT ERROR|Shader compilation failed' -Quiet) -or
        @(Select-String -Path $journal -Pattern '^MESURE ').Count -ne $mesures) {
        throw "Essai incomplet - $journal"
    }
    if ($mesures -eq 0 -and -not (Select-String -Path $journal -Pattern '^ARCHITECTURE_R_CAPTURES true$' -Quiet)) {
        throw "Captures non confirmées - $journal"
    }
    Write-Output "$nom $bilan"
}

if ($Essai -in @('Captures','Tout')) {
    Lancer 'captures' @('--script','tools/art_pipeline/validators/capturer_architecture_r.gd','--','--rejeu-reference')
}
if ($Essai -in @('Mesures','Tout')) {
    $profil = @('--script','tools/art_pipeline/validators/observer_vallee.gd','--','-','3','--rejeu-reference','--audit')
    for ($i=1; $i -le 2; $i++) {
        Lancer "b1-sans-$i" ($profil + @('--architecture','--sans-prototypes')) 8
        Lancer "b1-avec-$i" ($profil + '--architecture') 8
        Lancer "r-sans-$i" ($profil + @('--architecture-r','--sans-prototypes')) 8
        Lancer "r-avec-$i" ($profil + '--architecture-r') 8
    }
    Lancer 'r-sans-ombres' ($profil + @('--architecture-r','--sans-ombres')) 8
}
