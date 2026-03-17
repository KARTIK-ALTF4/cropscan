param(
    [string]$BaseUrl = "http://127.0.0.1:5000",
    [string]$ImagePath = ""
)

$ErrorActionPreference = "Stop"
$script:PassCount = 0
$script:FailCount = 0

function Write-Result {
    param(
        [string]$Name,
        [bool]$Passed,
        [string]$Detail
    )

    if ($Passed) {
        $script:PassCount++
        Write-Host "[PASS] $Name" -ForegroundColor Green
        if ($Detail) { Write-Host "       $Detail" }
    }
    else {
        $script:FailCount++
        Write-Host "[FAIL] $Name" -ForegroundColor Red
        if ($Detail) { Write-Host "       $Detail" }
    }
}

function Invoke-CurlTest {
    param(
        [string]$Name,
        [string[]]$CurlArgs,
        [int]$ExpectedStatus,
        [string]$BodyMustContain = ""
    )

    $tmp = [System.IO.Path]::GetTempFileName()

    try {
        $status = & curl.exe -sS -o $tmp -w "%{http_code}" @CurlArgs
        $body = Get-Content -Path $tmp -Raw

        $okStatus = ([int]$status -eq $ExpectedStatus)
        $okBody = $true
        if ($BodyMustContain -ne "") {
            $okBody = $body -match [regex]::Escape($BodyMustContain)
        }

        $passed = $okStatus -and $okBody
        $detail = "status=$status"
        if (-not $passed) {
            $detail = "$detail body=$body"
        }

        Write-Result -Name $Name -Passed $passed -Detail $detail
    }
    catch {
        Write-Result -Name $Name -Passed $false -Detail $_.Exception.Message
    }
    finally {
        Remove-Item -Path $tmp -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "Testing API routes at $BaseUrl" -ForegroundColor Cyan
Write-Host "Tip: Run backend server first in another terminal: C:/Python313/python.exe app.py" -ForegroundColor Yellow

Invoke-CurlTest -Name "GET /health" -CurlArgs @("$BaseUrl/health") -ExpectedStatus 200 -BodyMustContain "running"

Invoke-CurlTest -Name "POST /sensor valid" -CurlArgs @(
    "-X", "POST", "$BaseUrl/sensor",
    "-H", "Content-Type: application/json",
    "-d", '{"temperature":29,"humidity":62,"soil_moisture":41,"light":780}'
) -ExpectedStatus 200 -BodyMustContain "saved"

Invoke-CurlTest -Name "POST /sensor missing fields" -CurlArgs @(
    "-X", "POST", "$BaseUrl/sensor",
    "-H", "Content-Type: application/json",
    "-d", '{"temperature":29,"humidity":62}'
) -ExpectedStatus 400 -BodyMustContain "Missing fields"

Invoke-CurlTest -Name "GET /dashboard" -CurlArgs @("$BaseUrl/dashboard") -ExpectedStatus 200

Invoke-CurlTest -Name "POST /predict missing image" -CurlArgs @("-X", "POST", "$BaseUrl/predict") -ExpectedStatus 400 -BodyMustContain "image"

$invalidFile = Join-Path $env:TEMP "not_an_image.txt"
Set-Content -Path $invalidFile -Value "this is not an image" -Encoding Ascii
Invoke-CurlTest -Name "POST /predict invalid image" -CurlArgs @(
    "-X", "POST", "$BaseUrl/predict",
    "-F", "image=@$invalidFile"
) -ExpectedStatus 400 -BodyMustContain "Invalid or corrupted image"
Remove-Item -Path $invalidFile -Force -ErrorAction SilentlyContinue

if ($ImagePath -and (Test-Path $ImagePath)) {
    Invoke-CurlTest -Name "POST /predict valid image" -CurlArgs @(
        "-X", "POST", "$BaseUrl/predict",
        "-F", "image=@$ImagePath"
    ) -ExpectedStatus 200 -BodyMustContain "disease_name"
}
else {
    Write-Host "[SKIP] POST /predict valid image (provide -ImagePath to run this test)" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Summary: PASS=$script:PassCount FAIL=$script:FailCount" -ForegroundColor Cyan
if ($script:FailCount -gt 0) {
    exit 1
}
exit 0
