param(
    [string]$Godot = 'C:/Godot/godot.EXE',
    [string]$Suffixe = ''
)

$ErrorActionPreference = 'Stop'
$preuves = 'docs/mvp/previews'
foreach ($taille in @('1152x720','960x600')) {
    $journal = "$preuves/final-$taille$Suffixe.log"
    $arguments = @('--path','.','--resolution',$taille,'--log-file',$journal,'--script',
        'tools/art_pipeline/validators/observer_mvp.gd','--','mesure','--rejeu-reference')
    if ($taille -eq '960x600') { $arguments += '--economie' }
    $jeu = Start-Process $Godot -WindowStyle Normal -PassThru -ArgumentList $arguments
    $chrono = [Diagnostics.Stopwatch]::StartNew()
    $pic = 0L
    while (-not $jeu.WaitForExit(300)) {
        $jeu.Refresh()
        $pic = [Math]::Max($pic,$jeu.WorkingSet64)
        if ($chrono.Elapsed.TotalSeconds -gt 85) {
            $jeu.Kill()
            throw "Délai dépassé - $journal"
        }
    }
    $bilan = "RAM_MIO=$([Math]::Round($pic/1MB,2)) SORTIE=$($jeu.ExitCode)"
    Add-Content -LiteralPath $journal -Value $bilan
    if ($jeu.ExitCode -ne 0 -or @(Select-String -Path $journal -Pattern '^MESURE ').Count -ne 5 -or
        (Select-String -Path $journal -Pattern 'SCRIPT ERROR' -Quiet)) { throw "Essai incomplet - $journal" }
    Write-Output "$taille $bilan"
}
