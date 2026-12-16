# Local offline package verification. Does not launch GUI or browser.
param([string]$OutputRoot = [System.IO.Path]::GetTempPath(), [string]$ReportPath = '')
$ErrorActionPreference = 'Stop'
$package = $PSScriptRoot
$build = Get-Content -LiteralPath (Join-Path $package 'BUILD.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($build.branch -ne 'rust-migration' -or $build.experimental -ne $true -or $build.owner_pc_test -ne $false) {
    throw 'Unexpected build metadata'
}
if ($build.commit -notmatch '^[a-f0-9]{40}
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
) { throw 'Invalid source commit' }
foreach ($item in @(@{Name='Cargo.lock';Hash=$build.lock_sha256},@{Name='DEPENDENCIES.txt';Hash=$build.dependencies_sha256})) {
    if ($item.Hash -notmatch '^[a-fA-F0-9]{64}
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
    offline_bundle = 'pass'
    overwrite_protection = 'pass'
    records = $result.records
    gui_test = 'not_run'
    live_browser_test = 'not_run'
    merge_authorized = $false
}
$report | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root 'check-report.json') -Encoding UTF8
Write-Host "PASS: $root"
Write-Host 'GUI / real browser / owner acceptance are not verified.'
# All assertions passed. The expected rejected overwrite set LASTEXITCODE=1.
exit 0
) { throw "Missing dependency checksum: $($item.Name)" }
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
    offline_bundle = 'pass'
    overwrite_protection = 'pass'
    records = $result.records
    gui_test = 'not_run'
    live_browser_test = 'not_run'
    merge_authorized = $false
}
$report | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root 'check-report.json') -Encoding UTF8
Write-Host "PASS: $root"
Write-Host 'GUI / real browser / owner acceptance are not verified.'
# All assertions passed. The expected rejected overwrite set LASTEXITCODE=1.
exit 0
