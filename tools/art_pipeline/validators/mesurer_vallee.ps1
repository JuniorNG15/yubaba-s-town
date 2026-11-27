param(
    [string]$Godot = 'C:/Godot/godot.EXE',
    [ValidateSet('Serie','Continu','Captures')]
    [string]$Essai = 'Serie'
)

$ErrorActionPreference = 'Stop'
$dossier = 'docs/refonte_3d/previews_04'
New-Item -ItemType Directory -Force -Path "$dossier/mesures" | Out-Null

function Lancer-Vallee($nom, $resolution, $duree, $mode, $destination, $options = @()) {
    $journal = "$dossier/mesures/$nom.log"
    $arguments = @('--path','.','--resolution',$resolution,'--log-file',$journal,
        '--script','tools/art_pipeline/validators/observer_vallee.gd','--',$destination,$duree,$mode) + $options
    $jeu = Start-Process -FilePath $Godot -WindowStyle Normal -PassThru -ArgumentList $arguments
    $limite = [Diagnostics.Stopwatch]::StartNew()
    $pic = 0L
    $dernier = 0L
    while (-not $jeu.WaitForExit(300)) {
        $jeu.Refresh()
        $dernier = $jeu.WorkingSet64
        $pic = [Math]::Max($pic,$dernier)
        if ($limite.Elapsed.TotalSeconds -gt (30 + 8*[double]$duree) -or
            (Test-Path $journal) -and (Get-Item $journal).Length -gt 350000) {
            $jeu.Kill()
            throw "Essai interrompu - $journal"
        }
    }
    $resume = "RAM_PIC_MIO=$([Math]::Round($pic/1MB,2)) RAM_DERNIER_MIO=$([Math]::Round($dernier/1MB,2)) SORTIE=$($jeu.ExitCode)"
    Add-Content -LiteralPath $journal -Value $resume
    $resultats = Select-String -Path $journal -Pattern '^VALLEE ','^MESURE ','SCRIPT ERROR','^PNG '
    if ($jeu.ExitCode -ne 0 -or ($resultats -match 'SCRIPT ERROR')) {
        throw "Échec de l’essai - $journal"
    }
    Write-Output "$nom $resume"
}

switch ($Essai) {
    'Captures' {
        Lancer-Vallee 'captures' '1152x720' 0 '--rejeu-reference' "res://$dossier"
    }
    'Serie' {
        foreach ($resolution in @('960x600','1152x720')) {
            for ($i=1; $i -le 3; $i++) {
                Lancer-Vallee "rejeu-$resolution-$i" $resolution 5 '--rejeu-reference' '-'
            }
        }
        Lancer-Vallee 'autonome-1152x720' '1152x720' 5 '--autonome' '-'
        Lancer-Vallee 'economie-1152x720' '1152x720' 5 '--rejeu-reference' '-' @('--economie')
        Lancer-Vallee 'statique-1152x720' '1152x720' 5 '--rejeu-reference' '-' @('--statique')
    }
    'Continu' {
        Lancer-Vallee 'continu-1152x720' '1152x720' 600 '--rejeu-reference' '-' @('--continu')
    }
}
