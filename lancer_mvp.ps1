param(
    [string]$Godot = 'C:/Godot/godot.EXE',
    [ValidateSet('Rejeu','Direct')]
    [string]$Mode = 'Rejeu',
    [switch]$Economique
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Get-Command $Godot -ErrorAction SilentlyContinue)) { throw 'Indiquer le chemin de Godot avec -Godot.' }
if ($Mode -eq 'Rejeu' -and -not (Test-Path -LiteralPath 'data/runs/7a4df63c-5c2e-423e-bbff-e067c2dcaf93/events.jsonl')) {
    throw 'Journal de référence absent. Consulter le guide de lancement.'
}
$taille = if ($Economique) { '960x600' } else { '1152x720' }
$options = @()
if ($Mode -eq 'Rejeu') { $options += '--rejeu-reference' }
if ($Economique) { $options += '--economie' }
$arguments = @('--path','.', '--resolution',$taille)
if ($options.Count) { $arguments += (@('--') + $options) }
& $Godot @arguments
