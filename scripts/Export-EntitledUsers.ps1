<#
.SYNOPSIS
    Looks up in Active Directory every person who holds a market data entitlement and writes users.csv.
.DESCRIPTION
    Read-only. Takes the User column of entitlements.csv (the DACS and EMRS exports joined into one file, see
    docs/data-format.md), reads each account with Get-ADUser and writes users.csv (User, Name, Department, Desk, Enabled,
    LastLogon, LeaveDate) for `python -m mde review`. The desk comes from the attribute you name (Title by default; many firms
    keep the desk in Department, physicalDeliveryOfficeName or an extensionAttribute). LeaveDate is the account expiry date
    when one is set. Accounts that are not found are left out, so the review reports them as not in the directory.
    Needs the ActiveDirectory module (RSAT). Changes nothing.
.EXAMPLE
    .\Export-EntitledUsers.ps1 -EntitlementsPath .\data\entitlements.csv -OutputFolder .\data
.EXAMPLE
    .\Export-EntitledUsers.ps1 -EntitlementsPath .\data\entitlements.csv -DeskAttribute extensionAttribute3 -Server dc01.contoso.local
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $EntitlementsPath,
    [string] $DeskAttribute = 'Title',
    [string] $Server,
    [string] $OutputFolder = '.'
)
$ErrorActionPreference = 'Stop'
Import-Module ActiveDirectory
$names = Import-Csv -Path $EntitlementsPath | ForEach-Object { $_.User } | Where-Object { $_ } | Sort-Object -Unique
$common = @{ Properties = @('DisplayName', 'Department', 'Enabled', 'LastLogonDate', 'AccountExpirationDate', $DeskAttribute) }
if ($Server) { $common.Server = $Server }
$rows = foreach ($n in $names) {
    $u = Get-ADUser -Filter "SamAccountName -eq '$($n -replace "'", "''")'" @common
    if (-not $u) { Write-Verbose "not in the directory: $n"; continue }
    [pscustomobject]@{
        User       = $u.SamAccountName
        Name       = $u.DisplayName
        Department = $u.Department
        Desk       = $u.$DeskAttribute
        Enabled    = $u.Enabled
        LastLogon  = if ($u.LastLogonDate) { $u.LastLogonDate.ToString('yyyy-MM-dd') } else { '' }
        LeaveDate  = if ($u.AccountExpirationDate) { $u.AccountExpirationDate.ToString('yyyy-MM-dd') } else { '' }
    }
}
New-Item -ItemType Directory -Force -Path $OutputFolder | Out-Null
$out = Join-Path $OutputFolder 'users.csv'
$rows | Sort-Object User | Export-Csv -Path $out -NoTypeInformation -Encoding UTF8
Write-Host "$(@($rows).Count) of $(@($names).Count) entitled accounts found in the directory, written to $out"
