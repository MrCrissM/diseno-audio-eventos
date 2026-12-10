param(
  [string]$Mode,
  [string]$Voice = '',
  [string]$Manifest = '',
  [string]$OutDir = '',
  [double]$Rate = 1.0
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]

if ($Mode -eq 'list') {
  [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | ForEach-Object { '{0}|{1}|{2}' -f $_.DisplayName, $_.Language, $_.Gender }
  exit 0
}

$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) {
  $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
  $null = $t.Wait(-1)
  $t.Result
}

$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -like "*$Voice*" } | Select-Object -First 1
if (-not $v) { throw "voz no encontrada: $Voice" }
$synth.Voice = $v
$synth.Options.SpeakingRate = $Rate

$items = @(([IO.File]::ReadAllText($Manifest, [Text.Encoding]::UTF8) | ConvertFrom-Json) | ForEach-Object { $_ })
foreach ($it in $items) {
  $stream = Await ($synth.SynthesizeTextToStreamAsync([string]$it.text)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
  $in = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
  $fs = [IO.File]::Create((Join-Path $OutDir ($it.id + '.wav')))
  $in.CopyTo($fs)
  $fs.Close()
  $in.Close()
  'ok|' + $it.id
}
