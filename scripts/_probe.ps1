$ErrorActionPreference = 'SilentlyContinue'

Write-Output '=== OS ==='
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture | Format-List

Write-Output '=== COMPUTER SYSTEM ==='
Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, TotalPhysicalMemory, HypervisorPresent | Format-List

Write-Output '=== CPU ==='
Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, VirtualizationFirmwareEnabled, VMMonitorModeExtensions, SecondLevelAddressTranslationExtensions | Format-List

Write-Output '=== MEMORY ==='
$mem = Get-CimInstance Win32_OperatingSystem
Write-Output ("TotalVisibleMemoryMB: {0}" -f [math]::Round($mem.TotalVisibleMemorySize/1024,0))
Write-Output ("FreePhysicalMemoryMB: {0}" -f [math]::Round($mem.FreePhysicalMemory/1024,0))

Write-Output '=== DISKS ==='
Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | Select-Object DeviceID, @{n='SizeGB';e={[math]::Round($_.Size/1GB,1)}}, @{n='FreeGB';e={[math]::Round($_.FreeSpace/1GB,1)}} | Format-Table -AutoSize

Write-Output '=== OPTIONAL FEATURES ==='
foreach ($f in 'Microsoft-Hyper-V-All','VirtualMachinePlatform','Microsoft-Windows-Subsystem-Linux','HypervisorPlatform') {
  $feat = Get-WindowsOptionalFeature -Online -FeatureName $f
  if ($feat) { Write-Output ("{0}: {1}" -f $f, $feat.State) } else { Write-Output ("{0}: NOT FOUND" -f $f) }
}

Write-Output '=== SERVICES ==='
foreach ($s in 'vmms','vmcompute','com.docker.service','LxssManager','WSLService') {
  $svc = Get-Service -Name $s
  if ($svc) { Write-Output ("{0}: {1}" -f $s, $svc.Status) } else { Write-Output ("{0}: NOT FOUND" -f $s) }
}

Write-Output '=== COMMANDS ==='
foreach ($c in 'wsl','docker','qemu-system-x86_64','VBoxManage','vmrun','virsh') {
  $cmd = Get-Command $c
  if ($cmd) { Write-Output ("{0}: {1}" -f $c, $cmd.Source) } else { Write-Output ("{0}: NOT FOUND" -f $c) }
}

Write-Output '=== WSL STATUS ==='
& wsl.exe --status 2>&1

Write-Output '=== WSL LIST ==='
& wsl.exe --list --verbose 2>&1

Write-Output '=== DOCKER VERSION ==='
& docker version 2>&1

Write-Output '=== PROGRAM FILES CHECK ==='
foreach ($p in 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe','C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe','C:\Program Files\qemu\qemu-system-x86_64.exe','C:\Program Files\Docker\Docker\Docker Desktop.exe') {
  Write-Output ("{0}: {1}" -f $p, (Test-Path $p))
}
