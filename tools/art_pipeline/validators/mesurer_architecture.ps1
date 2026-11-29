param([string]$Godot = 'C:/Godot/godot.EXE')

$ErrorActionPreference = 'Stop'
$dossier = 'docs/refonte_3d/previews_05b1'
New-Item -ItemType Directory -Force -Path $dossier | Out-Null

function Lancer($nom, [string[]]$arguments, $mesures = 0, $images = 0) {
    $journal = "$dossier/$nom.log"
    $p = Start-Process $Godot -WindowStyle Normal -PassThru -ArgumentList (
        @('--path','.','--resolution','1152x720','--log-file',$journal) + $arguments)
    $pic = 0L
    $chrono = [Diagnostics.Stopwatch]::StartNew()
    while (-not $p.WaitForExit(300)) {
        $p.Refresh()
        $pic = [Math]::Max($pic,$p.WorkingSet64)
        if ($chrono.Elapsed.TotalSeconds -gt 150 -or
            ((Test-Path $journal) -and (Get-Item $journal).Length -gt 280000)) {
            $p.Kill()
            throw "Essai interrompu - $journal"
        }
    }
    $bilan = "RAM_MIO=$([Math]::Round($pic/1MB,2)) SORTIE=$($p.ExitCode)"
    Add-Content -LiteralPath $journal -Value $bilan
    if ($p.ExitCode -ne 0 -or (Select-String -Path $journal -Pattern 'SCRIPT ERROR|Shader compilation failed' -Quiet)) {
        throw "Échec - $journal"
    }
    if (@(Select-String -Path $journal -Pattern '^MESURE ').Count -ne $mesures -or
        @(Select-String -Path $journal -Pattern '^PNG .* 0$').Count -ne $images) {
        throw "Sortie incomplète - $journal"
    }
    Write-Output "$nom $bilan"
}

$parcours = @('--script','tools/art_pipeline/validators/observer_vallee.gd','--','-','5','--rejeu-reference')
Lancer 'topographie' ($parcours + '--urbanisme') 8
Lancer 'architecture' ($parcours + '--architecture') 8
Lancer 'terrasses' @('--script','tools/art_pipeline/validators/capturer_terrasses.gd','--','--rejeu-reference') 0 2
Lancer 'captures' @('--script','tools/art_pipeline/validators/capturer_architecture.gd','--','--rejeu-reference') 0 8
