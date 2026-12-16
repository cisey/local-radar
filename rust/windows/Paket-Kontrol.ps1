# Local offline package verification. Does not launch GUI or browser.
param([string]$OutputRoot = [System.IO.Path]::GetTempPath(), [string]$ReportPath = '')
$ErrorActionPreference = 'Stop'
$package = $PSScriptRoot
$build = Get-Content -LiteralPath (Join-Path $package 'BUILD.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($build.branch -ne 'rust-migration' -or $build.experimental -ne $true -or $build.owner_pc_test -ne $false) {
    throw 'Unexpected build metadata'
}
if ($build.commit -notmatch '^[a-f0-9]{40}$') { throw 'Invalid source commit' }
if ($build.lock_tracked -ne $true) { throw 'Cargo.lock must be tracked' }
foreach ($item in @(@{Name='Cargo.lock';Hash=$build.lock_sha256},@{Name='DEPENDENCIES.txt';Hash=$build.dependencies_sha256})) {
    if ($item.Hash -notmatch '^[a-fA-F0-9]{64}$') { throw "Missing dependency checksum: $($item.Name)" }
    $actual = (Get-FileHash -LiteralPath (Join-Path $package $item.Name) -Algorithm SHA256).Hash
    if ($actual -ne $item.Hash) { throw "Dependency checksum mismatch: $($item.Name)" }
}
$expected = @{}
foreach ($line in Get-Content -LiteralPath (Join-Path $package 'SHA256.txt')) {
    if ($line -notmatch '^([a-fA-F0-9]{64})  (local-radar(?:-gui)?\.exe)$') {
        throw "Invalid checksum line: $line"
    }
    if ($expected.ContainsKey($Matches[2])) { throw 'Duplicate checksum entry' }
    $expected[$Matches[2]] = $Matches[1]
}
foreach ($name in @('local-radar.exe','local-radar-gui.exe')) {
    if (-not $expected.ContainsKey($name)) { throw "Missing checksum: $name" }
    $actual = (Get-FileHash -LiteralPath (Join-Path $package $name) -Algorithm SHA256).Hash
    if ($actual -ne $expected[$name]) { throw "Checksum mismatch: $name" }
}
# Optional Python source ships separately from the native executables.
$manifest = Join-Path $package 'PYTHON-SOURCE-SHA256.txt'
if ($build.python_source_manifest_sha256 -notmatch '^[a-fA-F0-9]{64} ('local-radar-check-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
$request = Get-Content -LiteralPath (Join-Path $package 'offline_request.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$request.output_dir = Join-Path $root 'output'
$requestPath = Join-Path $root 'request.json'
$request | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $requestPath -Encoding UTF8
$resultText = & (Join-Path $package 'local-radar.exe') bundle --file $requestPath
if ($LASTEXITCODE -ne 0) { throw "Offline bundle failed: $LASTEXITCODE" }
$result = ($resultText -join "`n") | ConvertFrom-Json
if ($result.records -ne 2) { throw "Unexpected record count: $($result.records)" }
foreach ($name in @('places.json','places.csv','places.xlsx','places.kml','guide.json','guide.html','excluded.csv','summary.json')) {
    $path = Join-Path $request.output_dir $name
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing output: $name" }
    if ((Get-Item -LiteralPath $path).Length -eq 0) { throw "Empty output: $name" }
}
$summaryPath = Join-Path $request.output_dir 'summary.json'
$before = (Get-FileHash -LiteralPath $summaryPath -Algorithm SHA256).Hash
# A second attempt with the same output must fail, leaving the summary unchanged.
$old = $ErrorActionPreference
try {
    $ErrorActionPreference = 'Continue'
    & (Join-Path $package 'local-radar.exe') bundle --file $requestPath 2>$null | Out-Null
    $code = $LASTEXITCODE
} finally { $ErrorActionPreference = $old }
if ($code -eq 0 -or (Get-FileHash -LiteralPath $summaryPath -Algorithm SHA256).Hash -ne $before) {
    throw 'Overwrite protection failed'
}
$report = [ordered]@{
    commit = $build.commit
    run_id = $build.run_id
    checksums = 'pass'
    dependency_checksums = 'pass'
    python_source_checksums = 'pass'
    lock_tracked = $build.lock_tracked
    offline_bundle = 'pass'
    overwrite_protection = 'pass'
    records = $result.records
    gui_test = 'not_run'
    live_browser_test = 'not_run'
    merge_authorized = $false
}
$report | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root 'check-report.json') -Encoding UTF8
if ($ReportPath) {
    $target = [System.IO.Path]::GetFullPath($ReportPath)
    if (Test-Path -LiteralPath $target) { throw 'Report path already exists' }
    $report | ConvertTo-Json | Set-Content -LiteralPath $target -Encoding UTF8
}
Write-Host "PASS: $root"
Write-Host 'GUI / real browser / owner acceptance are not verified.'
# All assertions passed. The expected rejected overwrite set LASTEXITCODE=1.
exit 0
 -or
    (Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash -ne $build.python_source_manifest_sha256) {
    throw 'Python source manifest checksum mismatch'
}
$sourceExpected = @('ilce_ata.py','requirements.txt','rust/bridge/capture.py','rust/tests/district_compare_local.py',
    'local_radar/__init__.py','local_radar/classify.py','local_radar/config.py','local_radar/geo.py','local_radar/pipeline.py',
    'local_radar/render.py','local_radar/scraper.py','local_radar/storage.py','local_radar/text.py')
$sourceSeen = @{}
foreach ($line in Get-Content -LiteralPath $manifest) {
    if ($line -notmatch '^([a-fA-F0-9]{64})  ([a-zA-Z0-9_/.-]+) ('local-radar-check-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
$request = Get-Content -LiteralPath (Join-Path $package 'offline_request.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$request.output_dir = Join-Path $root 'output'
$requestPath = Join-Path $root 'request.json'
$request | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $requestPath -Encoding UTF8
$resultText = & (Join-Path $package 'local-radar.exe') bundle --file $requestPath
if ($LASTEXITCODE -ne 0) { throw "Offline bundle failed: $LASTEXITCODE" }
$result = ($resultText -join "`n") | ConvertFrom-Json
if ($result.records -ne 2) { throw "Unexpected record count: $($result.records)" }
foreach ($name in @('places.json','places.csv','places.xlsx','places.kml','guide.json','guide.html','excluded.csv','summary.json')) {
    $path = Join-Path $request.output_dir $name
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing output: $name" }
    if ((Get-Item -LiteralPath $path).Length -eq 0) { throw "Empty output: $name" }
}
$summaryPath = Join-Path $request.output_dir 'summary.json'
$before = (Get-FileHash -LiteralPath $summaryPath -Algorithm SHA256).Hash
# A second attempt with the same output must fail, leaving the summary unchanged.
$old = $ErrorActionPreference
try {
    $ErrorActionPreference = 'Continue'
    & (Join-Path $package 'local-radar.exe') bundle --file $requestPath 2>$null | Out-Null
    $code = $LASTEXITCODE
} finally { $ErrorActionPreference = $old }
if ($code -eq 0 -or (Get-FileHash -LiteralPath $summaryPath -Algorithm SHA256).Hash -ne $before) {
    throw 'Overwrite protection failed'
}
$report = [ordered]@{
    commit = $build.commit
    run_id = $build.run_id
    checksums = 'pass'
    dependency_checksums = 'pass'
    lock_tracked = $build.lock_tracked
    offline_bundle = 'pass'
    overwrite_protection = 'pass'
    records = $result.records
    gui_test = 'not_run'
    live_browser_test = 'not_run'
    merge_authorized = $false
}
$report | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root 'check-report.json') -Encoding UTF8
if ($ReportPath) {
    $target = [System.IO.Path]::GetFullPath($ReportPath)
    if (Test-Path -LiteralPath $target) { throw 'Report path already exists' }
    $report | ConvertTo-Json | Set-Content -LiteralPath $target -Encoding UTF8
}
Write-Host "PASS: $root"
Write-Host 'GUI / real browser / owner acceptance are not verified.'
# All assertions passed. The expected rejected overwrite set LASTEXITCODE=1.
exit 0
) { throw 'Invalid Python source manifest line' }
    $hash = $Matches[1]
    $name = $Matches[2]
    if ($name -cnotin $sourceExpected -or $sourceSeen.ContainsKey($name)) { throw "Unexpected or duplicate source path: $name" }
    $sourceSeen[$name] = $true
    if ((Get-FileHash -LiteralPath (Join-Path (Join-Path $package 'python-source') $name) -Algorithm SHA256).Hash -ne $hash) {
        throw "Python source checksum mismatch: $name"
    }
}
if ($sourceSeen.Count -ne $sourceExpected.Count) { throw 'Incomplete Python source manifest' }
$sourceRoot = Join-Path $package 'python-source'
$actualFiles = @(Get-ChildItem -LiteralPath $sourceRoot -Recurse -Force -File)
if ($actualFiles.Count -ne $sourceExpected.Count) { throw 'Unexpected files in Python source package' }
foreach ($file in $actualFiles) {
    $relative = $file.FullName.Substring($sourceRoot.Length+1).Replace('\','/')
    if ($relative -cnotin $sourceExpected) { throw "Unexpected source file: $relative" }
}
$root = Join-Path ([System.IO.Path]::GetFullPath($OutputRoot)) ('local-radar-check-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
$request = Get-Content -LiteralPath (Join-Path $package 'offline_request.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$request.output_dir = Join-Path $root 'output'
$requestPath = Join-Path $root 'request.json'
$request | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $requestPath -Encoding UTF8
$resultText = & (Join-Path $package 'local-radar.exe') bundle --file $requestPath
if ($LASTEXITCODE -ne 0) { throw "Offline bundle failed: $LASTEXITCODE" }
$result = ($resultText -join "`n") | ConvertFrom-Json
if ($result.records -ne 2) { throw "Unexpected record count: $($result.records)" }
foreach ($name in @('places.json','places.csv','places.xlsx','places.kml','guide.json','guide.html','excluded.csv','summary.json')) {
    $path = Join-Path $request.output_dir $name
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing output: $name" }
    if ((Get-Item -LiteralPath $path).Length -eq 0) { throw "Empty output: $name" }
}
$summaryPath = Join-Path $request.output_dir 'summary.json'
$before = (Get-FileHash -LiteralPath $summaryPath -Algorithm SHA256).Hash
# A second attempt with the same output must fail, leaving the summary unchanged.
$old = $ErrorActionPreference
try {
    $ErrorActionPreference = 'Continue'
    & (Join-Path $package 'local-radar.exe') bundle --file $requestPath 2>$null | Out-Null
    $code = $LASTEXITCODE
} finally { $ErrorActionPreference = $old }
if ($code -eq 0 -or (Get-FileHash -LiteralPath $summaryPath -Algorithm SHA256).Hash -ne $before) {
    throw 'Overwrite protection failed'
}
$report = [ordered]@{
    commit = $build.commit
    run_id = $build.run_id
    checksums = 'pass'
    dependency_checksums = 'pass'
    lock_tracked = $build.lock_tracked
    offline_bundle = 'pass'
    overwrite_protection = 'pass'
    records = $result.records
    gui_test = 'not_run'
    live_browser_test = 'not_run'
    merge_authorized = $false
}
$report | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root 'check-report.json') -Encoding UTF8
if ($ReportPath) {
    $target = [System.IO.Path]::GetFullPath($ReportPath)
    if (Test-Path -LiteralPath $target) { throw 'Report path already exists' }
    $report | ConvertTo-Json | Set-Content -LiteralPath $target -Encoding UTF8
}
Write-Host "PASS: $root"
Write-Host 'GUI / real browser / owner acceptance are not verified.'
# All assertions passed. The expected rejected overwrite set LASTEXITCODE=1.
exit 0
