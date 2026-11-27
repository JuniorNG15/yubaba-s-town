param(
    [string]$Godot = 'C:/Godot/godot.EXE',
    [ValidateSet('Mesures','Captures','Film','Tout','Optimisation','Visuels')]
    [string]$Essai = 'Tout'
)

$ErrorActionPreference = 'Stop'
$dossier = 'docs/refonte_3d/previews_05a'
New-Item -ItemType Directory -Force -Path $dossier | Out-Null

function Lancer($nom, [string[]]$arguments) {
    $journal = "$dossier/$nom.log"
    $option = @('--path','.','--resolution','1152x720','--log-file',$journal) + $arguments
    $jeu = Start-Process -FilePath $Godot -WindowStyle Normal -PassThru -ArgumentList $option
    $chrono = [Diagnostics.Stopwatch]::StartNew()
    $pic = 0L
    while (-not $jeu.WaitForExit(300)) {
        $jeu.Refresh()
        $pic = [Math]::Max($pic,$jeu.WorkingSet64)
        if ($chrono.Elapsed.TotalSeconds -gt 240 -or
            ((Test-Path $journal) -and (Get-Item $journal).Length -gt 350000)) {
            $jeu.Kill()
            throw "Essai interrompu - $journal"
        }
    }
    $bilan = "RAM_MIO=$([Math]::Round($pic/1MB,2)) SORTIE=$($jeu.ExitCode)"
    Add-Content -LiteralPath $journal -Value $bilan
    if ($jeu.ExitCode -ne 0 -or (Select-String -Path $journal -Pattern 'SCRIPT ERROR|Shader compilation failed' -Quiet)) {
        throw "Échec - $journal"
    }
    Write-Output "$nom $bilan"
}

if ($Essai -in @('Mesures','Tout')) {
    $profil = @('--script','tools/art_pipeline/validators/observer_vallee.gd','--','-','5','--rejeu-reference')
    Lancer 'reference-04' $profil
    Lancer 'urbanisme-05a-optimise' ($profil + '--urbanisme')
}
if ($Essai -eq 'Optimisation') {
    Lancer 'urbanisme-05a-optimise' @('--script','tools/art_pipeline/validators/observer_vallee.gd',
        '--','-','5','--rejeu-reference','--urbanisme')
}
if ($Essai -in @('Captures','Tout','Visuels')) {
    Lancer 'captures' @('--script','tools/art_pipeline/validators/capturer_urbanisme.gd','--',"res://$dossier",'--rejeu-reference')
}
if ($Essai -in @('Film','Tout','Visuels')) {
    Lancer 'film' @('--fixed-fps','24','--write-movie',"$dossier/traversee_05a.avi",
        '--script','tools/art_pipeline/validators/filmer_vallee.gd','--','--rejeu-reference','--urbanisme')
}
