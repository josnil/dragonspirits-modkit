#requires -Version 5.1
param([switch]$Install,[switch]$CheckOnly,[switch]$NoLaunch,[string]$GameDir)
$ErrorActionPreference='Stop'
$source=Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'runtime.ps1')

function Select-WorkshopGame {
    if (Test-Path -LiteralPath (Join-Path $source 'Game.exe')) {return $source}
    $steam=(Get-ItemProperty -LiteralPath 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    $found=@()
    if ($steam) {
        $libs=@($steam)
        $index=Join-Path $steam 'steamapps\libraryfolders.vdf'
        if (Test-Path -LiteralPath $index) {
            foreach($line in (Get-Content -LiteralPath $index -Encoding UTF8)) {
                if ($line -match '"path"\s+"([^"]+)"') {$libs+=$Matches[1].Replace('\\','\')}
            }
        }
        foreach($lib in $libs) {
            $game=Join-Path $lib 'steamapps\common\dragonspirits'
            if (Test-Path -LiteralPath (Join-Path $game 'neoui\epatch\loader.rb')) {$found+=[IO.Path]::GetFullPath($game)}
        }
    }
    Add-Type -AssemblyName System.Windows.Forms
    foreach($game in ($found | Select-Object -Unique)) {
        if ([Windows.Forms.MessageBox]::Show("在此目录安装龙魂 MOD 工坊？备份会保存在游戏目录。"+[Environment]::NewLine+$game,'确认游戏目录','YesNo') -eq 'Yes') {return $game}
    }
    $picker=New-Object Windows.Forms.FolderBrowserDialog
    $picker.Description='请选择龙魂游戏根目录（包含 Game.exe 和 neoui 文件夹）'
    $picker.ShowNewFolderButton=$false
    if ($picker.ShowDialog() -ne 'OK') {throw '未选择游戏目录，已取消。'}
    return $picker.SelectedPath
}

try {
    if (!$GameDir) {$GameDir=Select-WorkshopGame}
    $GameDir=(Get-Item -LiteralPath $GameDir).FullName
    if ($GameDir -ne $source) {$Install=$true}
    Write-Host ('[1/3] 检查游戏与写入权限  '+$GameDir)
    foreach ($name in @('Game.exe','System\RGSS300.dll','neoui\epatch\loader.rb','Data\Scripts.rvdata2','GameData\Creatures.rvdatax','GameData\Skills.rvdatax','GameData\Talents.rvdatax','GameData\HoldItems.rvdatax','GameData\States.rvdatax')) {
        if (!(Test-Path -LiteralPath (Join-Path $GameDir $name) -PathType Leaf)) {throw "缺少 $name 。请选择正确的游戏目录，或在 Steam 验证游戏文件。"}
    }
    $loader=[IO.File]::ReadAllText((Join-Path $GameDir 'neoui\epatch\loader.rb'))
    if (!$loader.Contains('s001-party-effect.rb')) {throw '游戏加载器版本不兼容，未修改游戏。'}
    if ($Install -and !$CheckOnly -and (Get-Process -Name Game,RGD -ErrorAction SilentlyContinue | Where-Object {$_.Path -and (Split-Path $_.Path -Parent) -eq $GameDir})) {throw '请退出游戏，再重新安装。'}
    foreach($dir in @($GameDir,(Join-Path $GameDir 'ModKit'),(Join-Path $GameDir 'Mods'))) {
        if (Test-Path -LiteralPath $dir) {
            $probe=Join-Path $dir ([guid]::NewGuid().ToString()+'.tmp')
            try {[IO.File]::Open($probe,'CreateNew','Write','None').Dispose(); [IO.File]::Delete($probe)}
            catch {throw "无法写入 $dir 。请检查该目录的写入权限。"}
        }
    }
    Write-Host '[2/3] 检查 Python 3.10+、pythonw 和 Tk 图形环境…'
    $exe=Find-WorkshopPython
    if (!$exe) {
        if ($CheckOnly) {throw '缺少可用的 Python 和 Tk。请正常运行安装器以自动配置。'}
        Write-Host '未找到可用环境，将下载工坊专用运行环境。不会修改系统 PATH。'
        $exe=Install-WorkshopPython
    }
    Write-Host ('运行环境  '+$exe)
    if ($CheckOnly) {Write-Host '环境检查通过。';exit 0}
    if ($Install) {
        Write-Host '[3/3] 安装工坊并配置游戏接口…'
        & $exe -E -s -B -X utf8 (Join-Path $PSScriptRoot 'install.py') $GameDir
        if ($LASTEXITCODE -ne 0) {throw '工坊安装失败，请检查上方信息。'}
    } else {Write-Host '[3/3] 准备启动工坊…'}
    if (!$NoLaunch) {
        $gui=Join-Path (Split-Path $exe -Parent) 'pythonw.exe'
        Start-Process -FilePath $gui -WorkingDirectory $GameDir -ArgumentList '-E -s -B "ModKit\editor.py"'
    }
} catch {
    Write-Host ('操作未完成  '+$_.Exception.Message) -ForegroundColor Red
    exit 1
}
