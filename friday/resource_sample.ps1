# Invoked by resource_probe.py via Windows PowerShell. Emit numeric samples only.
$ErrorActionPreference = 'Stop'
$clock = [Diagnostics.Stopwatch]::StartNew()
$filter = "Name = 'python.exe' OR Name = 'pythonw.exe' OR Name = 'msedgewebview2.exe'"
$fields = 'ProcessId','ParentProcessId','Name','CommandLine','CreationDate','UserModeTime','KernelModeTime','WorkingSetSize'
$gpuAvailable = $true
for ($i = 0; $i -le $count; $i++) {
    if ($i) { Start-Sleep -Milliseconds 1000 }
    $processes = Get-CimInstance Win32_Process -Filter $filter -Property $fields
    $time = $clock.Elapsed.TotalSeconds
    $rows = @(foreach ($p in $processes) {
        if ($p.Name -eq 'msedgewebview2.exe') { $role = 'web' }
        elseif ($p.CommandLine -match '\s-m\s+"?friday\.island_quick"?(?:\s|$)') { $role = 'island' }
        elseif ($p.CommandLine -match '\s-m\s+"?friday\.(voice|launch)"?(?:\s|$)' -or
                $p.CommandLine -match '(?:^|[\\/\s"])friday[\\/]launch\.py"?(?:\s|$)') { $role = 'app' }
        else { continue }
        if ($null -eq $p.CreationDate) { continue }
        [PSCustomObject]@{
            pid = $p.ProcessId
            parent = $p.ParentProcessId
            role = $role
            born = $p.CreationDate.ToUniversalTime().Ticks
            cpu = ([double]$p.UserModeTime + [double]$p.KernelModeTime) / 1e7
            ram = $p.WorkingSetSize
        }
    })
    $gpu = @()
    if ($gpuAvailable -and ($rows.role -contains 'app')) {
        try {
            $engines = Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine -Property Name,UtilizationPercentage
            $gpu = @(foreach ($engine in $engines) {
                if ($engine.Name -match '^pid_(\d+)_(.+)$' -and
                    $rows.pid -contains [int]$Matches[1] -and
                    $null -ne $engine.UtilizationPercentage) {
                    ,@([int]$Matches[1], $Matches[2], [double]$engine.UtilizationPercentage)
                }
            })
        } catch { $gpuAvailable = $false }
    }
    [PSCustomObject]@{t=$time; rows=$rows; gpu=$gpu} | ConvertTo-Json -Compress -Depth 5
    if ($rows.role -notcontains 'app') { break }
}
