param([switch]$RejeuSeul)

$ErrorActionPreference = 'Stop'
$preuves = 'docs/mvp/soutenance'
$journal = if ($RejeuSeul) { "$preuves/lanceur-hors-ligne.log" } else { "$preuves/lanceurs.log" }

function Verifier-Client([string]$mode, [string[]]$options, [int]$secondes) {
    $avant = @(Get-Process godot -ErrorAction SilentlyContinue | ForEach-Object Id)
    $commande = @('-NoProfile','-ExecutionPolicy','Bypass','-File','.\lancer_mvp.ps1') + $options
    $lanceur = Start-Process powershell -WindowStyle Hidden -PassThru -ArgumentList $commande
    $client = $null
    try {
        $limite = [Diagnostics.Stopwatch]::StartNew()
        while ($limite.Elapsed.TotalSeconds -lt 25 -and $null -eq $client) {
            Start-Sleep -Milliseconds 300
            $nouveaux = @(Get-Process godot -ErrorAction SilentlyContinue | Where-Object { $_.Id -notin $avant })
            if ($nouveaux.Count -eq 1) { $client = $nouveaux[0] }
        }
        if ($null -eq $client) { throw "Processus Godot introuvable pour $mode" }
        $tcp = 0
        $udp = 0
        $observations = 0
        $fenetre = $false
        $mesure = [Diagnostics.Stopwatch]::StartNew()
        while ($mesure.Elapsed.TotalSeconds -lt $secondes) {
            if ($client.WaitForExit(1100)) { throw "Godot est sorti pendant $mode" }
            $client.Refresh()
            $fenetre = $fenetre -or ($client.MainWindowHandle -ne 0)
            $motif = '\s' + $client.Id + '\s*$'
            $tcp = [Math]::Max($tcp,@(netstat.exe -ano -p tcp | Select-String $motif).Count)
            $udp = [Math]::Max($udp,@(netstat.exe -ano -p udp | Select-String $motif).Count)
            $observations++
        }
        "MODE=$mode FENETRE=$fenetre OBSERVATIONS=$observations TCP_MAX=$tcp UDP_MAX=$udp"
        if (-not $fenetre -or ($mode -eq 'Rejeu' -and ($tcp -or $udp))) {
            throw "Le contrôle du lanceur $mode a échoué"
        }
    }
    finally {
        if ($null -ne $client -and -not $client.HasExited) {
            [void]$client.CloseMainWindow()
            if (-not $client.WaitForExit(4000)) { $client.Kill() }
        }
        if (-not $lanceur.HasExited) { [void]$lanceur.WaitForExit(1000) }
    }
}

& {
    'powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Economique'
    foreach ($port in @(9092,11434,8780,8765)) {
        $sonde = [Net.Sockets.TcpClient]::new()
        try {
            try { [void]$sonde.ConnectAsync('127.0.0.1',$port).Wait(350) } catch {}
            "PORT_$port=$($sonde.Connected)"
        } finally { $sonde.Dispose() }
    }
    Verifier-Client 'Rejeu' @('-Economique') 18
    if ($RejeuSeul) {
        'LANCEUR_REJEU_OK'
        return
    }
    'python -B backend/preparer_kafka.py'
    & ./.venv/Scripts/python.exe -B backend/preparer_kafka.py
    if ($LASTEXITCODE -ne 0) { throw 'Kafka indisponible' }
    $tcp = [Net.Sockets.TcpClient]::new()
    try {
        try { [void]$tcp.ConnectAsync('127.0.0.1',8780).Wait(600) }
        catch { if ($tcp.Connected) { throw } }
        if ($tcp.Connected) { throw 'Le port HTTP appartient à un service existant' }
    } finally { $tcp.Dispose() }
    'python -B backend/serveur.py'
    $p = Start-Process ./.venv/Scripts/python.exe -WindowStyle Hidden -PassThru -ArgumentList @('-B','backend/serveur.py')
    try {
        $etat = $null
        for ($i=0; $i -lt 12 -and $null -eq $etat; $i++) {
            if ($p.HasExited) { throw "Arrêt prématuré de l’API" }
            try { $etat = Invoke-RestMethod 'http://127.0.0.1:8780/api/state' -TimeoutSec 2 }
            catch { Start-Sleep -Milliseconds 300 }
        }
        if ($null -eq $etat -or $etat.active) { throw "État initial de l’API indisponible" }
        'API_STATE_OK active=false'
        'powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Mode Direct'
        Verifier-Client 'Direct' @('-Mode','Direct') 11
    }
    finally {
        if (-not $p.HasExited) { $p.Kill(); $p.WaitForExit() }
    }
    'LANCEURS_OK'
} | Tee-Object -FilePath $journal
