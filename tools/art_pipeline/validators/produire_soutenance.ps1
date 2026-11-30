param([string]$Godot = 'C:/Godot/godot.EXE', [switch]$CapturesSeules)

$ErrorActionPreference = 'Stop'
$preuves = 'docs/mvp/soutenance'
New-Item -ItemType Directory -Force -Path $preuves | Out-Null
$scene = @('--script','tools/art_pipeline/validators/filmer_soutenance.gd','--','--rejeu-reference','--economie')

function Produire($nom,[string[]]$arguments,[int]$limite,[string]$preuve) {
    $journal = "$preuves/$nom.log"
    $jeu = Start-Process $Godot -WindowStyle Normal -PassThru -ArgumentList (
        @('--path','.','--resolution','960x600','--log-file',$journal) + $arguments)
    if (-not $jeu.WaitForExit($limite*1000)) {
        $jeu.Kill()
        throw "Délai dépassé - $journal"
    }
    if ($jeu.ExitCode -ne 0 -or (Select-String $journal -Pattern 'SCRIPT ERROR' -Quiet) -or
        -not (Select-String $journal -Pattern $preuve -Quiet)) {
        Get-Content $journal -Tail 20
        throw "Génération incomplète - $journal"
    }
    Get-Content $journal -Tail 3
}

Produire 'captures' ($scene + '--captures-seules') 65 '^CAPTURES_SOUTENANCE true$'
if (-not $CapturesSeules) {
    $video = "$preuves/secours_mvp.avi"
    if (Test-Path -LiteralPath $video) { throw "La vidéo existe déjà - $video" }
    Produire 'film' ($scene + '--images-video') 205 '^FILM_SOUTENANCE '
    & ./.venv/Scripts/python.exe -B tools/art_pipeline/validators/assembler_video_mvp.py '.godot/soutenance-images' $video
    if ($LASTEXITCODE -ne 0) { throw 'Assemblage de la vidéo incomplet' }
}
