# Windows PowerShell 5.1
$version = '3.14.11'
$arch = if ($env:PROCESSOR_ARCHITEW6432 -eq 'ARM64' -or $env:PROCESSOR_ARCHITECTURE -eq 'ARM64') {'arm64'} elseif ([Environment]::Is64BitOperatingSystem) {'amd64'} else {'win32'}
# Full runtime hashes from https://www.python.org/ftp/python/index-windows.json
$hashes = @{
    amd64='3cc72b5a42e613a1927f9fcf8c595760164fb488ec86db37bda4d6c6f0e75d6e'
    win32='5119eea8fb723aea86d537e346a30d7b8819454ccc3ebc16fd013f5cafffae55'
    arm64='4aebca86f3c049fbea42fc3b22991b5e8db01e6f9ec705e9d7b1253c649039af'
}
$cache = Join-Path $env:LOCALAPPDATA "DragonSpirits-ModKit\Python-$version-$arch"
$package = "python-$version-$arch.zip"

function Test-WorkshopPython([string]$exe) {
    if (!$exe -or $exe -match '\\WindowsApps\\' -or !(Test-Path -LiteralPath $exe -PathType Leaf)) {return $false}
    if (!(Test-Path -LiteralPath (Join-Path (Split-Path $exe -Parent) 'pythonw.exe') -PathType Leaf)) {return $false}
    try {
        $process = Start-Process -FilePath $exe -ArgumentList ('-I -B "' + $PSScriptRoot + '\check_env.py"') -WindowStyle Hidden -PassThru
        if (!$process.WaitForExit(12000)) { $process.Kill(); return $false }
        return ($process.ExitCode -eq 0)
    } catch {return $false}
}

function Find-WorkshopPython {
    $paths = @()
    if (Test-Path -LiteralPath $cache) {
        $paths += Get-ChildItem -LiteralPath $cache -Filter 'ready-*' -Directory | Sort-Object LastWriteTime -Descending | ForEach-Object {Join-Path $_.FullName 'python.exe'}
    }
    $paths += Get-Command -Name python.exe,python3.exe -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object {$_.Source}
    foreach ($base in @('HKCU:\SOFTWARE\Python\PythonCore','HKLM:\SOFTWARE\Python\PythonCore','HKLM:\SOFTWARE\WOW6432Node\Python\PythonCore')) {
        foreach ($reg in (Get-ChildItem -LiteralPath $base -ErrorAction SilentlyContinue)) {
            $key=Get-Item -LiteralPath ($reg.PSPath+'\InstallPath') -ErrorAction SilentlyContinue
            if ($key -and $key.GetValue('')) { $paths+=Join-Path $key.GetValue('') 'python.exe' }
        }
    }
    foreach ($candidate in ($paths | Select-Object -Unique)) {
        if (Test-WorkshopPython $candidate) {return $candidate}
    }
}

function Get-WorkshopSources {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    if (!('WorkshopNet' -as [type])) { Add-Type -Path (Join-Path $PSScriptRoot 'net.cs') }
    $sources = @('www.python.org/ftp/python','mirrors.huaweicloud.com/python','mirrors.tuna.tsinghua.edu.cn/python','registry.npmmirror.com/-/binary/python')
    $jobs = foreach ($source in $sources) {
        $url="https://$source/$version/$package"
        [pscustomobject]@{Url=$url;Name=$source.Split('/')[0];Task=[WorkshopNet]::Sample($url);Rate=0.0}
    }
    $watch=[Diagnostics.Stopwatch]::StartNew()
    while ($watch.Elapsed.TotalSeconds -lt 11 -and ($jobs | Where-Object {!$_.Task.IsCompleted})) {Start-Sleep -Milliseconds 100}
    foreach ($job in $jobs) {
        if ($job.Task.IsCompleted) { $job.Rate=$job.Task.Result }
        if ($job.Rate -gt 0) {Write-Host ('  {0,-35} {1,8:N0} KiB/s' -f $job.Name,$job.Rate)}
        else {Write-Host ('  '+$job.Name+'   未取得有效测速结果')}
    }
    $ranked=@($jobs | Where-Object {$_.Rate -gt 0} | Sort-Object Rate -Descending)
    $ranked+=@($jobs | Where-Object {$_.Rate -eq 0})
    $ranked
}

function Install-WorkshopPython {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Directory]::CreateDirectory($cache) | Out-Null
    $archive=Join-Path $cache $package
    if (!(Test-Path -LiteralPath $archive -PathType Leaf) -or (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $hashes[$arch]) {
        Write-Host '正在并行测速，每个来源试读 512 KiB…'
        $ok=$false
        foreach ($source in (Get-WorkshopSources)) {
            $part=Join-Path $cache ([guid]::NewGuid().ToString()+'.part')
            try {
                Write-Host ('下载 Python '+$version+'  '+$arch+'  ·  '+$source.Name)
                [WorkshopNet]::Download($source.Url,$part)
                if ((Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ne $hashes[$arch]) {throw 'SHA-256 校验失败'}
                Move-Item -LiteralPath $part -Destination $archive -Force
                $ok=$true
                break
            } catch {Write-Warning $_.Exception.Message}
            finally {if ([IO.File]::Exists($part)) {[IO.File]::Delete($part)}}
        }
        if (!$ok) {throw "未能下载经校验的运行环境。可将 https://www.python.org/ftp/python/$version/$package 放入 $cache 后重试。"}
    }
    Write-Host '校验通过，正在配置工坊专用 Python 和 Tcl/Tk…'
    $id=[guid]::NewGuid().ToString()
    $stage=Join-Path $cache "stage-$id"
    [IO.Compression.ZipFile]::ExtractToDirectory($archive,$stage)
    if (!(Test-WorkshopPython (Join-Path $stage 'python.exe'))) {throw "运行环境无法启动。请检查系统兼容性与安全软件。目录 $stage"}
    $dest=Join-Path $cache "ready-$id"
    [IO.Directory]::Move($stage,$dest)
    return (Join-Path $dest 'python.exe')
}
