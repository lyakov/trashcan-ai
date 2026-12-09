<#
.SYNOPSIS
  Ask a TrashCan AI model one question from Windows PowerShell.

.EXAMPLE
  .\ask.ps1 "What does THP do in one sentence?"
  .\ask.ps1 -m quality "Compare B-trees and LSM trees."
  Get-Content notes.txt | .\ask.ps1 -m fast "Summarize this:"

.NOTES
  Needs the user environment variable TRASHCAN_API_KEY (see
  docs/06-serving-and-clients.md, section 6.6). TRASHCAN_HOST is optional
  and defaults to http://trashcan:8080.
#>
param(
    [Alias('m')][ValidateSet('fast', 'code', 'code-think', 'quality')][string]$Model = 'code',
    [Parameter(Position = 0, ValueFromRemainingArguments = $true)][string[]]$Question
)

$ErrorActionPreference = 'Stop'
$hostUrl = if ($env:TRASHCAN_HOST) { $env:TRASHCAN_HOST } else { 'http://trashcan:8080' }
if (-not $env:TRASHCAN_API_KEY) {
    Write-Error 'TRASHCAN_API_KEY is not set. See docs/06-serving-and-clients.md section 6.6.'
}

$prompt = ($Question -join ' ')
$piped = @($input) -join "`n"
if ($piped) { $prompt = "$prompt`n`n$piped" }
if (-not $prompt.Trim()) { Write-Error 'Usage: ask.ps1 [-m fast|code|code-think|quality] "question"' }

$body = @{ model = $Model; messages = @(@{ role = 'user'; content = $prompt }) } | ConvertTo-Json -Depth 5
$response = Invoke-RestMethod -Uri "$hostUrl/v1/chat/completions" -Method Post `
    -Headers @{ Authorization = "Bearer $($env:TRASHCAN_API_KEY)" } `
    -ContentType 'application/json; charset=utf-8' `
    -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) `
    -TimeoutSec 900
$response.choices[0].message.content
