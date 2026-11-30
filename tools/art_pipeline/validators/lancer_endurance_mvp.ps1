param([string]$Godot = 'C:/Godot/godot.EXE')

$ErrorActionPreference = 'Stop'
$preuves = 'docs/mvp/soutenance'
New-Item -ItemType Directory -Force -Path $preuves | Out-Null
$journal = "$preuves/endurance.log"
$rss = "$preuves/memoire.csv"
'secondes,rss_octets,prive_octets,handles' | Set-Content -Encoding ASCII $rss
$p = Start-Process $Godot -WindowStyle Normal -PassThru -ArgumentList @(
    '--path','.','--resolution','960x600','--log-file',$journal,
    '--script','tools/art_pipeline/validators/endurance_mvp.gd','--','--rejeu-reference','--economie')
$chrono = [Diagnostics.Stopwatch]::StartNew()
$prochain = 0
while (-not $p.WaitForExit(800)) {
    if ($chrono.Elapsed.TotalSeconds -ge $prochain) {
        $p.Refresh()
        '{0},{1},{2},{3}' -f [int]$chrono.Elapsed.TotalSeconds,$p.WorkingSet64,$p.PrivateMemorySize64,$p.HandleCount |
            Add-Content -Encoding ASCII $rss
        $prochain += 10
    }
    if ($chrono.Elapsed.TotalSeconds -gt 990 -or
        ((Test-Path $journal) -and (Get-Item $journal).Length -gt 250000)) {
        $p.Kill()
        throw "Test interrompu, consulter $journal"
    }
}
"SORTIE=$($p.ExitCode)" | Add-Content -Encoding ASCII $journal
Get-Content -Tail 5 $journal
if ($p.ExitCode -ne 0 -or -not (Select-String $journal -Pattern '^ENDURANCE_OK ' -Quiet) -or
    (Select-String $journal -Pattern 'SCRIPT ERROR|ENDURANCE_ECHEC|Shader compilation failed' -Quiet)) {
    throw "Endurance en échec, consulter $journal"
}
