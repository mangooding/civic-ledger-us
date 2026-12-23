param([switch]$Install,[switch]$Remove)
$ErrorActionPreference = 'Stop'
$name='CivicLedgerUS-Daily'
$worker=Join-Path $PSScriptRoot 'collector.py'
$exe=(Get-Command pythonw.exe -CommandType Application).Source
$argv='-X utf8 "'+$worker+'" --mode daily'
$task=Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($task -and ($task.Actions.Arguments -ne $argv -or $task.Actions.Execute -ne $exe)) {
    throw 'Scheduled task name already in use by another application.'
}
if ($Remove) {
    if ($task) {Unregister-ScheduledTask -TaskName $name -Confirm:$false}
    python -X utf8 "$PSScriptRoot\scheduler_state.py" off
    exit
}
if ($Install -and !$task) {
    $action=New-ScheduledTaskAction -Execute $exe -Argument $argv -WorkingDirectory $PSScriptRoot
    $who=[Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $who -LogonType Interactive -RunLevel Limited
    $next=(Get-Date).Date.AddMinutes(([Math]::Floor((Get-Date).TimeOfDay.TotalMinutes/15)+1)*15)
    $trigger=New-ScheduledTaskTrigger -Once -At $next -RepetitionInterval (New-TimeSpan -Minutes 15)
    $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 45)
    Register-ScheduledTask -TaskName $name -Action $action -Principal $principal -Settings $settings -Trigger $trigger -Description 'Civic Ledger US daily public roster updates. Check local schedule every 15 minutes.' | Out-Null
}
$task=Get-ScheduledTask -TaskName $name
if ($Install -and $task.State -eq 'Disabled') {Enable-ScheduledTask -TaskName $name | Out-Null}
$info=Get-ScheduledTaskInfo -TaskName $name
$task | Select-Object TaskName,State
$info | Format-List LastRunTime,NextRunTime,LastTaskResult
if($Install) {python -X utf8 "$PSScriptRoot\scheduler_state.py" on}
