<#
  .SYNOPSIS
  Runs FreeDV's unit tests.

  .DESCRIPTION
  This script runs every unit test executable (*Test.exe) in a folder, one after another, and
  reports which of them failed. A test fails if it exits with anything other than zero or if it
  takes longer than the allowed time.

  With -SanitizerMode, sanitizer diagnostics fail a test in addition to nonzero exit status,
  crashes and timeouts. Instrumentation does not excuse functional failures.

  The folder is expected to be the one produced by the
  "collect_unit_tests" build target, which also contains the DLLs that the tests need.

  .INPUTS
  None. You can't pipe objects to this script.

  .OUTPUTS
  The script outputs each test's own output followed by a summary to the console, and exits
  with 1 if any test failed.

  .EXAMPLE
  PS> .\RunUnitTests.ps1 -TestFolder C:\freedv\unit_tests

  .EXAMPLE
  PS> .\RunUnitTests.ps1 -SanitizerMode

#>

param (
    [ValidateNotNullOrEmpty()]
    [string]
    # The folder containing the unit test executables and their DLLs.
    $TestFolder = $PSScriptRoot,

    [ValidateRange(1, 86400)]
    [int]
    # The longest that any one test is allowed to run for, in seconds.
    $TimeoutSeconds = 900,

    [switch]
    # Also fail on sanitizer reports, including reports followed by exit status zero.
    $SanitizerMode
)

# What a sanitizer's report starts with (the same as ctest goes by).
$sanitizerPattern = 'WARNING: ThreadSanitizer|ERROR: ThreadSanitizer|FATAL: ThreadSanitizer|ERROR: AddressSanitizer|ERROR: LeakSanitizer|ERROR: RealtimeSanitizer|UndefinedBehaviorSanitizer|runtime error:'

# Whether an exit code is from a crash rather than the test itself: an unhandled exception
# (an NTSTATUS error code, 0xC0000000 and up, which is negative as a signed number) or abort(),
# which exits with 3.
function Test-CrashExitCode([int]$exitCode) {
    return ($exitCode -lt 0) -or ($exitCode -eq 3)
}

$tests = @(Get-ChildItem -Path $TestFolder -Filter "*Test.exe" | Sort-Object Name)
if ($tests.Count -eq 0) {
    Write-Host "No unit tests found in $TestFolder"
    exit 1
}

$fixture = Join-Path $TestFolder "all.wav"
$fixtureHash = Join-Path $TestFolder "all.wav.sha256"
$expectedFixture = "88cad4597e0b3be99d70ffd216e4f0c0b83fe353017dad369893068260f1fc5a"
if (-not (Test-Path -LiteralPath $fixture -PathType Leaf) -or
    -not (Test-Path -LiteralPath $fixtureHash -PathType Leaf) -or
    (Get-Content -LiteralPath $fixtureHash -Raw).Trim() -ne "$expectedFixture  all.wav" -or
    (Get-FileHash -LiteralPath $fixture -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedFixture) {
    throw "Required speech fixture is missing or does not match the approved recording"
}

$failed = @()
foreach ($test in $tests) {
    Write-Host "=== $($test.Name)"

    $outputFile = Join-Path $TestFolder "$($test.BaseName).stdout.log"
    $errorFile = Join-Path $TestFolder "$($test.BaseName).stderr.log"
    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()

    $process = Start-Process -FilePath $test.FullName -WorkingDirectory $TestFolder -NoNewWindow -PassThru `
        -RedirectStandardOutput $outputFile -RedirectStandardError $errorFile

    # Without this, ExitCode isn't available once the process has ended.
    $handle = $process.Handle

    $timedOut = -not $process.WaitForExit($TimeoutSeconds * 1000)
    if ($timedOut) {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
    }

    # Also waits for the test's output to finish being written.
    $process.WaitForExit()
    $stopwatch.Stop()

    Get-Content -Path $outputFile -ErrorAction SilentlyContinue | Write-Host
    Get-Content -Path $errorFile -ErrorAction SilentlyContinue | Write-Host

    $seconds = [int]$stopwatch.Elapsed.TotalSeconds
    if ($timedOut) {
        Write-Host "=== $($test.Name): FAILED (still running after $TimeoutSeconds seconds)"
        $failed += $test.Name
    }
    elseif ($SanitizerMode) {
        $reports = @(Select-String -Path $outputFile, $errorFile -Pattern $sanitizerPattern -ErrorAction SilentlyContinue)
        if ($reports.Count -gt 0) {
            Write-Host "=== $($test.Name): FAILED (sanitizer report, exit code $($process.ExitCode), $seconds seconds)"
            $failed += $test.Name
        }
        elseif (Test-CrashExitCode $process.ExitCode) {
            Write-Host "=== $($test.Name): FAILED (crashed, exit code $($process.ExitCode), $seconds seconds)"
            $failed += $test.Name
        }
        elseif ($process.ExitCode -ne 0) {
            Write-Host "=== $($test.Name): FAILED (functional exit code $($process.ExitCode), $seconds seconds)"
            $failed += $test.Name
        }
        else {
            Write-Host "=== $($test.Name): passed ($seconds seconds)"
        }
    }
    elseif ($process.ExitCode -ne 0) {
        Write-Host "=== $($test.Name): FAILED (exit code $($process.ExitCode), $seconds seconds)"
        $failed += $test.Name
    }
    else {
        Write-Host "=== $($test.Name): passed ($seconds seconds)"
    }
}

Write-Host ""
if ($failed.Count -eq 0) {
    Write-Host "All $($tests.Count) unit tests passed"
    exit 0
}

Write-Host "$($failed.Count) of $($tests.Count) unit tests FAILED:"
foreach ($name in $failed) {
    Write-Host "    $name"
}
exit 1
