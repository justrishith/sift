# Builds site/sift-extension.zip from extension/ for the landing page download.
# The zip must contain the extension files at its root (manifest.json first),
# because Chrome loads the unzipped folder as an unpacked extension.

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression.FileSystem

$root = Split-Path -Parent $PSScriptRoot
$src = Join-Path $root "extension"
$dst = Join-Path $root "site\sift-extension.zip"

if (-not (Test-Path (Join-Path $src "manifest.json"))) {
  throw "no manifest.json in $src"
}

# Fail loudly if the shipped model is missing: the popup's engine row would
# report "model missing" and every image would fall through to Gemini.
$model = Join-Path $src "model\sift-local.onnx"
if (-not (Test-Path $model)) {
  throw "missing $model - run ml/train.py then ml/export_quant.py"
}

if (Test-Path $dst) { Remove-Item $dst -Force }

$zip = [IO.Compression.ZipFile]::Open($dst, "Create")
try {
  Get-ChildItem $src -Recurse -File | ForEach-Object {
    $rel = $_.FullName.Substring($src.Length + 1).Replace("\", "/")
    $entry = $zip.CreateEntry($rel, [IO.Compression.CompressionLevel]::Optimal)
    $out = $entry.Open()
    try {
      $in = [IO.File]::OpenRead($_.FullName)
      try { $in.CopyTo($out) } finally { $in.Dispose() }
    } finally { $out.Dispose() }
  }
} finally {
  $zip.Dispose()
}

$mb = [math]::Round((Get-Item $dst).Length / 1MB, 2)
$count = ([IO.Compression.ZipFile]::OpenRead($dst)).Entries.Count
Write-Output "wrote site/sift-extension.zip ($mb MB, $count files)"
