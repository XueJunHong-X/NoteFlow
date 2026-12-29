# NoteFlow 发布前校验（Windows PowerShell 5+）
#
# 用法：
#   .\scripts\release.ps1 -Zip .\dist\NoteFlow-v0.3.0-win64.zip
#
# 六项校验（任一不通过即以非零退出码结束）：
#   1. 版本一致        zip 文件名、README 当前版本声明都 == 仓库根 VERSION
#   2. README 附件信息  附件名 / 大小 / SHA-256 与真实 zip 一致
#   3. VERSION.txt     包内 NoteFlow\VERSION.txt 存在且为 v<版本>
#   4. latest.json     包内 NoteFlow\latest.json 存在且版本 / 附件名一致
#   5. 真实笔记未进包  tests\sample_images\real 的内容哈希与路径都不在包内
#   6. 凭据/配置未进包 .env、config.json 不在包内
#
# 说明：本脚本只读校验，不改 Release、不改 tag、不自动上传。

param(
    [Parameter(Mandatory = $true)][string]$Zip,
    # 校验结束后保留解压目录（排查用）；默认删除
    [switch]$KeepTemp
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Results = @()
function Add-Result {
    param([string]$Tag, [string]$Item, [bool]$Ok, [string]$Detail)
    $script:Results += [pscustomobject]@{ Tag = $Tag; Item = $Item; Ok = $Ok; Detail = $Detail }
}

# ---------------------------------------------------------------- 版本源
$VersionFile = Join-Path $Root "VERSION"
if (-not (Test-Path $VersionFile)) {
    throw "找不到版本文件：$VersionFile（VERSION 是版本唯一源）"
}
$Version = ((Get-Content $VersionFile -Raw).Trim() -replace '^[vV]', '')

if (-not (Test-Path $Zip)) {
    throw "找不到待校验的 zip：$Zip"
}
$ZipPath = (Resolve-Path $Zip).Path
$ZipName = Split-Path $ZipPath -Leaf
$ExpectedName = "NoteFlow-v$Version-win64.zip"

$ReadmePath = Join-Path $Root "README.md"
$Readme = if (Test-Path $ReadmePath) { Get-Content $ReadmePath -Raw } else { "" }

# ---------------------------------------------------------------- 1. 版本一致
Add-Result "版本" "zip 文件名与 VERSION 一致" ($ZipName -eq $ExpectedName) "实际 $ZipName，期望 $ExpectedName（VERSION=$Version）"
# README 只声明当前版本，不再自己维护版本号；这里核对它与 VERSION 是否一致
$declaredMatch = [regex]::Match($Readme, "当前版本：\*\*v([0-9]+\.[0-9]+\.[0-9]+)\*\*")
$declaredVersion = if ($declaredMatch.Success) { $declaredMatch.Groups[1].Value } else { "未声明" }
Add-Result "版本" "README 当前版本与 VERSION 一致" ($declaredMatch.Success -and $declaredVersion -eq $Version) "README 声明 $declaredVersion，VERSION=$Version"

# ---------------------------------------------------------------- 解压到临时目录
$Temp = Join-Path ([System.IO.Path]::GetTempPath()) ("noteflow_release_" + [guid]::NewGuid().ToString("N"))
Expand-Archive -Path $ZipPath -DestinationPath $Temp -Force
$PackageDir = Join-Path $Temp "NoteFlow"

try {
    # ------------------------------------------------------------ 2. README 附件名/大小/SHA-256
    # 当前表格把「N 字节」和「SHA-256 `hex`」写在同一个单元格，中间没有额外的
    # 「大小 |」列；因此按包含附件名的那一整行取值，不能依赖旧版列布局或固定字符窗口。
    $readmeLine = $Readme -split "\r?\n" | Where-Object {
        $_ -match [regex]::Escape("NoteFlow-v$Version-win64.zip") -and $_ -match "SHA-256"
    } | Select-Object -First 1
    if (-not $readmeLine) {
        Add-Result "README" "附件名/大小/SHA-256" $false "README 未登记 v$Version 的附件信息（附件名、大小、SHA-256）"
    } else {
        $sizeMatch = [regex]::Match($readmeLine, "([0-9][0-9,]*)\s*字节")
        $hashMatch = [regex]::Match($readmeLine, 'SHA-256\s*`([0-9a-fA-F]{64})`')
        $ReadmeSize = if ($sizeMatch.Success) { [int64]($sizeMatch.Groups[1].Value -replace ",", "") } else { -1 }
        $ReadmeHash = if ($hashMatch.Success) { $hashMatch.Groups[1].Value.ToLower() } else { "未登记" }
        $ActualSize = (Get-Item $ZipPath).Length
        $ActualHash = (Get-FileHash -Path $ZipPath -Algorithm SHA256).Hash.ToLower()

        Add-Result "README" "附件名" $readmeLine.Contains("NoteFlow-v$Version-win64.zip") "README 需包含 $ExpectedName"
        Add-Result "README" "附件大小" ($ReadmeSize -eq $ActualSize) "README $ReadmeSize 字节，实际 $ActualSize 字节"
        Add-Result "README" "附件 SHA-256" ($hashMatch.Success -and $ReadmeHash -eq $ActualHash) "README $ReadmeHash，实际 $ActualHash"
    }

    # ------------------------------------------------------------ 3. VERSION.txt 进包
    $VersionTxt = Join-Path $PackageDir "VERSION.txt"
    $VersionTxtOk = $false
    if (Test-Path $VersionTxt) {
        $VersionTxtValue = ([System.IO.File]::ReadAllText($VersionTxt).Trim() -replace '^\uFEFF', '')
        $VersionTxtOk = ($VersionTxtValue -eq "v$Version")
    } else {
        $VersionTxtValue = "包内缺少 VERSION.txt"
    }
    Add-Result "版本" "VERSION.txt 进包" $VersionTxtOk "内容 $VersionTxtValue"

    # ------------------------------------------------------------ 4. latest.json
    $LatestPath = Join-Path $PackageDir "latest.json"
    if (-not (Test-Path $LatestPath)) {
        Add-Result "版本" "latest.json" $false "包内缺少 latest.json"
    } else {
        try {
            $Latest = [System.IO.File]::ReadAllText($LatestPath) | ConvertFrom-Json
            $LatestOk = ($Latest.version -eq "v$Version") -and ($Latest.artifact -eq $ExpectedName)
            Add-Result "版本" "latest.json" $LatestOk "version=$($Latest.version)，artifact=$($Latest.artifact)"
        } catch {
            Add-Result "版本" "latest.json" $false "latest.json 解析失败：$($_.Exception.Message)"
        }
    }

    # ------------------------------------------------------------ 5. 真实笔记未进包
    $RealDir = Join-Path $Root "tests\sample_images\real"
    $RealHashes = @{}
    if (Test-Path $RealDir) {
        Get-ChildItem $RealDir -Recurse -File | ForEach-Object {
            $RealHashes[(Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()] = $_.Name
        }
    }
    $RealHits = @()
    Get-ChildItem $PackageDir -Recurse -File | ForEach-Object {
        $segments = $_.FullName.Substring($PackageDir.Length).ToLower() -split "[\\/]"
        if ($segments -contains "real") { $RealHits += $_.FullName }
        elseif ($RealHashes.Count -gt 0) {
            $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
            if ($RealHashes.ContainsKey($hash)) { $RealHits += $_.FullName }
        }
    }
    $RealDetail = if ($RealHashes.Count -eq 0) { "本机没有真实样本目录，仅按路径名核对" } else { "按 $($RealHashes.Count) 个真实样本哈希 + 路径名双查" }
    Add-Result "红线" "真实笔记未进包" ($RealHits.Count -eq 0) ($(if ($RealHits.Count -eq 0) { $RealDetail } else { "命中 $($RealHits.Count) 个：" + (($RealHits | Select-Object -First 3) -join "、") }))

    # ------------------------------------------------------------ 6. .env / config.json 未进包
    $SecretHits = @()
    Get-ChildItem $PackageDir -Recurse -File | ForEach-Object {
        $name = $_.Name.ToLower()
        if ($name -eq ".env" -or $name -like "*.env" -or $name -eq "config.json") { $SecretHits += $_.FullName }
    }
    Add-Result "红线" ".env / config.json 未进包" ($SecretHits.Count -eq 0) ($(if ($SecretHits.Count -eq 0) { "包内未发现凭据文件" } else { "命中 $($SecretHits.Count) 个：" + (($SecretHits | Select-Object -First 3) -join "、") }))
}
finally {
    if (-not $KeepTemp -and (Test-Path $Temp)) {
        Remove-Item $Temp -Recurse -Force
    } elseif ($KeepTemp) {
        Write-Host "解压目录保留：$Temp" -ForegroundColor DarkGray
    }
}

# ---------------------------------------------------------------- 结论
Write-Host ""
Write-Host ("=" * 72)
Write-Host "NoteFlow 发布校验  ·  $ZipName  ·  v$Version"
Write-Host ("-" * 72)
foreach ($item in $Results) {
    $mark = if ($item.Ok) { "通过" } else { "不通过" }
    Write-Host ("[{0}] {1}  {2}  {3}" -f $item.Tag, $item.Item, $mark, $item.Detail)
}
$Failed = $Results | Where-Object { -not $_.Ok }
Write-Host ("-" * 72)
if ($Failed) {
    Write-Host "未通过项：" -ForegroundColor Red
    foreach ($item in $Failed) { Write-Host ("  · [{0}] {1} —— {2}" -f $item.Tag, $item.Item, $item.Detail) -ForegroundColor Red }
    Write-Host "最终判定：不可发布" -ForegroundColor Red
    Write-Host ("=" * 72)
    exit 1
}
Write-Host "最终判定：可发布" -ForegroundColor Green
Write-Host ("=" * 72)
exit 0
