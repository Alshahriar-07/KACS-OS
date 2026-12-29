$ErrorActionPreference = 'SilentlyContinue'

Write-Output '=== WHOAMI / PRIVILEGE ==='
whoami
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Write-Output ("IsAdministrator: {0}" -f $isAdmin)

Write-Output '=== WSL VERSION ==='
& wsl.exe --version 2>&1

Write-Output '=== WSL ALL ==='
& wsl.exe --list --all --verbose 2>&1

Write-Output '=== DOCKER INFO ==='
& docker info 2>&1

Write-Output '=== DOCKER CONTEXT ==='
& docker context ls 2>&1

Write-Output '=== HYPERV REQUIREMENTS ==='
$ci = Get-ComputerInfo -Property 'HyperVRequirement*','HyperVisorPresent','CsHypervisorPresent','HyperVRequirementVirtualizationFirmwareEnabled'
$ci | Format-List

Write-Output '=== VM COMPUTE / WSL SERVICES DETAIL ==='
foreach ($s in 'vmcompute','WSLService','hns','com.docker.service') {
  $svc = Get-CimInstance Win32_Service -Filter ("Name='{0}'" -f $s)
  if ($svc) { Write-Output ("{0}: State={1} StartMode={2} Path={3}" -f $s, $svc.State, $svc.StartMode, $svc.PathName) } else { Write-Output ("{0}: NOT FOUND" -f $s) }
}

Write-Output '=== DOCKER DIR ==='
Get-ChildItem 'C:\Users\alsha\AppData\Local\Programs\DockerDesktop' -ErrorAction SilentlyContinue | Select-Object Name, Mode | Format-Table -AutoSize

Write-Output '=== RUNNING PROCESSES RELATED TO VM/DOCKER/WSL ==='
Get-Process | Where-Object { $_.ProcessName -match 'docker|wsl|vm|vbox|qemu|hyper' } | Select-Object ProcessName, Id | Format-Table -AutoSize

Write-Output '=== SYSTEMINFO TAIL ==='
& systeminfo.exe 2>&1 | Select-String -Pattern 'Hyper-V|Virtualization|Virtual Machine|Memory|System Model|Processor' -Context 0,1

Write-Output '=== NETWORK TEST ==='
try {
  $r = Invoke-WebRequest -Uri 'https://cdimage.kali.org/' -Method Head -TimeoutSec 15 -UseBasicParsing
  Write-Output ("kali.org HTTP {0}" -f $r.StatusCode)
} catch {
  Write-Output ("kali.org error: {0}" -f $_.Exception.Message)
}
