param([string]$Compiler)
$ErrorActionPreference = 'Stop'
if (!$Compiler) {
    $Compiler = (Get-Command makensis.exe -ErrorAction SilentlyContinue).Source
    if (!$Compiler) {
        $Compiler = Get-Item "$env:ProgramFiles\NSIS\makensis.exe",
            "${env:ProgramFiles(x86)}\NSIS\makensis.exe",
            "$env:LOCALAPPDATA\electron-builder\Cache\nsis\nsis-*\makensis.exe" -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
    }
}
if (!$Compiler) { throw 'Supply the NSIS 3 compiler with -Compiler PATH\makensis.exe' }

$root = Split-Path -Parent $PSScriptRoot
$zip = Join-Path $root 'release\GitGetIt-windows-x64.zip'
$expected = (Get-Content "$zip.sha256" -Raw).Split(' ')[0]
if ((Get-FileHash $zip).Hash -ne $expected) { throw 'Windows release checksum mismatch' }
$stage = New-Item -ItemType Directory -Path (Join-Path $root "build\setup-$([guid]::NewGuid())")
try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, $stage.FullName)
    $app = Join-Path $stage.FullName 'GitGetIt-windows-x64'
    foreach ($required in 'GitGetIt.exe','resources\python\python.exe','resources\backend\desktop.py',
             'resources\client-id','resources\app\dist\index.html','resources\app\electron\main.cjs') {
        if (!(Test-Path -LiteralPath (Join-Path $app $required) -PathType Leaf)) { throw "Missing $required" }
    }
    $version = (Get-Content "$app\resources\app\package.json" -Raw | ConvertFrom-Json).version
    if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid application version' }

    Add-Type -AssemblyName System.Drawing
    $image = [Drawing.Image]::FromFile("$app\resources\app\dist\logo.png")
    $bitmap = [Drawing.Bitmap]::new($image, 48, 48)
    $icon = [Drawing.Icon]::FromHandle($bitmap.GetHicon())
    $stream = [IO.File]::Create("$app\GitGetIt.ico")
    try { $icon.Save($stream) } finally {
        $stream.Dispose()
        $icon.Dispose()
        $bitmap.Dispose()
        $image.Dispose()
    }

    # Emit literal deletes and non-recursive directory removals, deepest first.
    $entries = Get-ChildItem -LiteralPath $app -Force -Recurse
    $commands = foreach ($entry in ($entries | Sort-Object FullName -Descending)) {
        $relative = $entry.FullName.Substring($app.Length + 1)
        if ($relative -match '[$!\r\n]') { throw "Unsupported NSIS path $relative" }
        $operation = if ($entry.PSIsContainer) { 'RMDir' } else { 'Delete' }
        '{0} "$INSTDIR\{1}"' -f $operation,$relative
    }
    $commands | Set-Content -LiteralPath "$stage\remove.nsh" -Encoding UTF8
    $size = [math]::Ceiling((($entries | Where-Object { !$_.PSIsContainer } | Measure-Object Length -Sum).Sum) / 1KB)
    & $Compiler /V2 "/DSTAGE=$stage" "/DAPPVERSION=$version" "/DSIZEKB=$size" "$PSScriptRoot\GitGetIt.nsi"
    if ($LASTEXITCODE) { throw "NSIS exited with code $LASTEXITCODE" }
    $out = Join-Path $PSScriptRoot 'GitGetIt-Setup-windows-x64.exe'
    Move-Item -LiteralPath "$stage\GitGetIt-Setup-windows-x64.exe" -Destination $out -Force
    $hash = (Get-FileHash $out).Hash.ToLowerInvariant()
    "$hash  $(Split-Path -Leaf $out)" | Set-Content -LiteralPath "$out.sha256" -Encoding ascii
    Get-Item $out | Select-Object FullName,Length
} finally {
    $resolved = (Resolve-Path -LiteralPath $stage.FullName).Path
    if ((Split-Path -Parent $resolved) -eq (Join-Path $root 'build') -and
        (Split-Path -Leaf $resolved) -match '^setup-[0-9a-f-]{36}$') {
        Remove-Item -LiteralPath $resolved -Force -Recurse
    }
}
