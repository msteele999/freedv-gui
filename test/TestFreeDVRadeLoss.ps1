<#
  .SYNOPSIS
  Executes RADE loss test of FreeDV.

  .DESCRIPTION
  Exercises the selected RADE mode through the Windows audio path and compares its feature loss.
  RADEV1 retains its existing upper-threshold policy (-LossThreshold or software baseline x 1.10,
  including the existing local fallback when matching tools are unavailable). RADEV2 requires
  a valid software baseline and accepts only baseline +/-10%. The metric clips remain 100/300.
  Use -ModeToTest explicitly. Legacy -LossThreshold callers select RADEV1; existing
  incoming baseline/default-tool callers retain RADEV2. CI forwards the mode explicitly.
  Corpus integrity, child exit status, required outputs and failure diagnostics remain gating.

  .INPUTS
  None. You can't pipe objects to this script.

  .OUTPUTS
  The script outputs FreeDV and loss.py logging as well as a final Passed/Failures summary to the console.

  .EXAMPLE
  PS> .\TestFreeDVRadeLoss.ps1 -RadioToComputerDevice "CABLE Output (VB-Audio Virtual Cable)" -ComputerToRadioDevice "Speakers (VB-Audio Virtual Cable)" -ComputerToSpeakerDevice "Line 1 (Virtual Audio Cable)" -MicrophoneToComputerDevice "Line 1 (Virtual Audio Cable)"

#>

param (
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]
    # The sound device to receive RX audio from. Also used to record FreeDV's TX output, as it is the
    # recording half of the same virtual cable that ComputerToRadioDevice plays into.
    $RadioToComputerDevice,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]
    # The sound device to emit decoded audio to.
    $ComputerToSpeakerDevice,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]
    # The sound device to receive analog audio from.
    $MicrophoneToComputerDevice,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]
    # The sound device to emit TX audio to. Also used to play the recorded TX audio back into
    # FreeDV's RX input, as it is the playback half of the same virtual cable that RadioToComputerDevice records from.
    $ComputerToRadioDevice,

    [ValidateScript({ $_ -gt 0 -and -not [double]::IsNaN($_) -and -not [double]::IsInfinity($_) })]
    [double]
    # The selected mode's software-only baseline; see its distinct acceptance policy above.
    # When left at 0 (the default) it is computed with rade_tx_wav/rade_rx_wav on all.wav (see .DESCRIPTION).
    $BaselineLoss = 0,

    [ValidateScript({ $_ -gt 0 -and -not [double]::IsNaN($_) -and -not [double]::IsInfinity($_) })]
    [double]
    # Stable V1 callers supply their existing upper threshold, without rounding it again.
    $LossThreshold = 0,

    [ValidateSet("RADEV1", "RADEV2")]
    [string]
    $ModeToTest = "RADEV2",

    [string]
    # Directory containing rade_tx_wav.exe / rade_rx_wav.exe (from a rade_c build), used to compute
    # the baseline when -BaselineLoss is not supplied. Auto-detected when possible.
    $RadeCToolsDir = "",

    [string]
    # Path or filename of the Python interpreter used to run loss.py.
    $PythonBinary = "python.exe")

$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $false
$script:lossProcesses = New-Object 'System.Collections.Generic.List[System.Diagnostics.Process]'

# The round trip's loss may differ from the baseline by up to this fraction either way.
$LossTolerance = 0.10
$RadeV1ThresholdMultiplier = 1.10
$FallbackLossThreshold = 0.0891
if ($PSBoundParameters.ContainsKey("LossThreshold") -and $PSBoundParameters.ContainsKey("BaselineLoss")) {
    throw "Supply LossThreshold or BaselineLoss, not both"
}
if (-not $PSBoundParameters.ContainsKey("ModeToTest") -and $PSBoundParameters.ContainsKey("LossThreshold")) {
    # Preserve stable's threshold-only call contract without mislabeling V2 reports.
    $ModeToTest = "RADEV1"
}
if ($ModeToTest -eq "RADEV2" -and $PSBoundParameters.ContainsKey("LossThreshold")) {
    throw "RADEV2 requires symmetric baseline bounds; LossThreshold is RADEV1-only"
}
if ($env:RADE_BASELINE_MODE -and $env:RADE_BASELINE_MODE -ne $ModeToTest) {
    throw "Baseline waveform does not match selected mode"
}
Write-Host "RADE loss mode: $ModeToTest"

<#
    .Description
    Runs all.wav through the rade_c software-only path (rade_tx_wav -> rade_rx_wav -> loss.py) and returns
    its feature loss (the baseline). Returns $null if the tools, test corpus or loss figure can't be found, in
    which case the test fails. Mirrors compute_baseline_loss() in test/test_rade_loss.sh.
#>
# Diagnostic I/O is best effort and never supplies the functional verdict.
$script:soxDiagnostics = New-Object 'System.Collections.Generic.List[object]'
function Write-SoxDiagnosticNote([string]$text) {
    try { [Console]::Error.WriteLine($text) } catch {}
}

function Write-SoxDiagnosticFile([string]$path, [string]$text) {
    try {
        [IO.File]::WriteAllText($path, $text, [Text.UTF8Encoding]::new($false))
    } catch {
        Write-SoxDiagnosticNote "Could not write diagnostic file ${path}: $_"
    }
}

function Start-DiagnosticSoxProcess($process, [string]$label) {
    $process.StartInfo.RedirectStandardOutput = $true
    $process.StartInfo.RedirectStandardError = $true
    $directory = $process.StartInfo.WorkingDirectory
    if (-not $directory) { $directory = (Get-Location).Path }
    $record = @{ label = $label; executable = $process.StartInfo.FileName;
        arguments = [string]$process.StartInfo.Arguments; process = $process;
        directory = $directory; stdout = $null; stderr = $null; capture_error = $null }
    # Preserve the original launch exception and process exit code. Diagnostic
    # registration/draining errors after launch must not change the test result.
    [void]$process.Start()
    try {
        $script:soxDiagnostics.Add($record)
        $record.stdout = $process.StandardOutput.ReadToEndAsync()
        $record.stderr = $process.StandardError.ReadToEndAsync()
    } catch {
        $record.capture_error = [string]$_
        Write-SoxDiagnosticNote "Could not initialize SoX diagnostic capture: $_"
    }
}

function Save-SoxDiagnostics {
    # One shared deadline, not a timeout per stream or child. Do not terminate
    # children, wait for process exit, or wait indefinitely for pipe completion.
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $index = 0
    try {
        foreach ($record in $script:soxDiagnostics) {
            $prefix = Join-Path $record.directory "sox-$index-$($record.label)"
            try {
                $exited = $record.process.HasExited
                $exitCode = if ($exited) { $record.process.ExitCode } else { $null }
                $tasks = [Threading.Tasks.Task[]]@(@($record.stdout, $record.stderr) |
                    Where-Object { $_ -is [Threading.Tasks.Task] })
                $remaining = [Math]::Max(0, 3000 - [int]$clock.ElapsedMilliseconds)
                if ($exited -and $tasks.Count -gt 0 -and $remaining -gt 0) {
                    try { [void][Threading.Tasks.Task]::WaitAll($tasks, $remaining) } catch {}
                }
                $complete = $true
                $streamStates = @{}
                foreach ($stream in @('stdout', 'stderr')) {
                    $task = $record[$stream]
                    $streamStates[$stream] = if ($null -eq $task) { "unavailable" } else { [string]$task.Status }
                    if ($null -ne $task -and $task.Status -eq [Threading.Tasks.TaskStatus]::RanToCompletion) {
                        # Result is read only after successful completion: no wait.
                        Write-SoxDiagnosticFile "$prefix.$stream.log" $task.Result
                    } else {
                        $complete = $false
                    }
                }
                $metadata = @{ executable = $record.executable; arguments = $record.arguments;
                    process_exited = $exited; exit_code = $exitCode; pipe_reads_complete = $complete; stream_states = $streamStates;
                    capture_error = $record.capture_error; total_drain_wait_budget_ms = 3000;
                    note = "Existing test harness owns child lifetime; diagnostics never determine its verdict" }
                Write-SoxDiagnosticFile "$prefix.json" ($metadata | ConvertTo-Json)
            } catch {
                Write-SoxDiagnosticNote "Could not finish SoX diagnostic capture: $_"
            }
            $index++
        }
    } catch {
        Write-SoxDiagnosticNote "Could not enumerate SoX diagnostic captures: $_"
    }
}

function Read-LossProcess {
    param ([System.Diagnostics.Process]$Process)
    $stdout = $Process.StandardOutput.ReadToEndAsync()
    $stderr = $Process.StandardError.ReadToEndAsync()
    if (-not $Process.WaitForExit(240000)) {
        try { $Process.Kill() } catch {}
        $Process.WaitForExit()
        throw "Loss-test child process timed out"
    }
    return @{ Output = $stdout.Result; Error = $stderr.Result }
}

function Get-RadeBaselineLoss {
    param (
        $current_loc,
        $RadeCToolsDir,
        $PythonBinary,
        $ModeToTest
    )

    # Locate rade_tx_wav.exe / rade_rx_wav.exe from a rade_c build.
    $candidates = New-Object System.Collections.Generic.List[string]
    if ($RadeCToolsDir) { $candidates.Add($RadeCToolsDir) }
    $candidates.Add("$current_loc")
    $candidates.Add((Join-Path $current_loc "_deps\freedv_backend-build\rade_build\src"))
    $found = Get-ChildItem -Path $current_loc -Recurse -Filter "rade_tx_wav.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { $candidates.Add($found.DirectoryName) }

    $toolsDir = $null
    foreach ($c in $candidates) {
        if ($c -and (Test-Path (Join-Path $c "rade_tx_wav.exe")) -and (Test-Path (Join-Path $c "rade_rx_wav.exe"))) {
            $toolsDir = $c
            break
        }
    }
    if (-not $toolsDir) {
        Write-Host "Could not find rade_tx_wav.exe / rade_rx_wav.exe; pass -RadeCToolsDir or -BaselineLoss."
        return $null
    }

    $allWav = Join-Path $current_loc "rade_loss_src\wav\all.wav"
    if (-not (Test-Path $allWav)) {
        Write-Host "Could not find $allWav for baseline computation."
        return $null
    }

    $baseIn      = Join-Path $current_loc "baseline_in.wav"
    $baseTxWav   = Join-Path $current_loc "baseline_tx.wav"
    $baseDecoded = Join-Path $current_loc "baseline_decoded.wav"
    $baseTxF     = Join-Path $current_loc "baseline_txfeatures.f32"
    $baseRxF     = Join-Path $current_loc "baseline_rxfeatures.f32"

    # rade_tx_wav requires 16 kHz mono 16-bit PCM (all.wav already is); normalise defensively.
    # Output of the native tools is captured (not left on the pipeline) so it can't corrupt the return value.
    $toolOut = & sox.exe $allWav -r 16000 -c 1 -b 16 -e signed-integer $baseIn 2>&1
    Write-SoxDiagnosticFile (Join-Path $current_loc "sox-baseline-resample.log") ($toolOut -join [Environment]::NewLine)
    if ($LASTEXITCODE -ne 0) { Write-Host "$toolOut"; return $null }

    # Prepend the tools directory to PATH so librade.dll resolves next to the executables.
    $oldPath = $env:PATH
    $env:PATH = "$toolsDir;$env:PATH"
    try {
        # Reference and GUI must select the same waveform in both directions.
        [string[]]$modeFlags = @()
        if ($ModeToTest -eq "RADEV2") { $modeFlags = @("--v2") }
        $toolOut = & (Join-Path $toolsDir "rade_tx_wav.exe") @modeFlags -f $baseTxF $baseIn $baseTxWav 2>&1
        if ($LASTEXITCODE -ne 0) { Write-Host "$toolOut"; return $null }
        $toolOut = & (Join-Path $toolsDir "rade_rx_wav.exe") @modeFlags -f $baseRxF $baseTxWav $baseDecoded 2>&1
        if ($LASTEXITCODE -ne 0) { Write-Host "$toolOut"; return $null }
    }
    finally {
        $env:PATH = $oldPath
    }

    $baselineOutput = & $PythonBinary (Join-Path $current_loc "rade_loss_src\loss.py") $baseTxF $baseRxF --clip_start 100 --clip_end 300 2>&1
    $lossExitCode = $LASTEXITCODE
    Write-Host "software-only baseline: $baselineOutput"
    if ($lossExitCode -ne 0 -or -not (Test-Path $baseTxF) -or -not (Test-Path $baseRxF) -or
            (Get-Item $baseTxF).Length -eq 0 -or (Get-Item $baseRxF).Length -eq 0) { return $null }

    $m = [regex]::Match(($baselineOutput -join "`n"), 'loss:\s*(\S+)')
    if (-not $m.Success) { return $null }

    $baselineLoss = 0.0
    if (-not [double]::TryParse($m.Groups[1].Value, [Globalization.NumberStyles]::Float,
            [cultureinfo]::InvariantCulture, [ref]$baselineLoss) -or $baselineLoss -le 0 -or
            [double]::IsNaN($baselineLoss) -or [double]::IsInfinity($baselineLoss)) { return $null }

    return $baselineLoss
}

<#
    .Description
    Starts FreeDV in RX mode listening on the real sound card, plays the given wav file back into it, then
    compares the resulting RX RADE features against the reference txfeatures.f32 using loss.py. Returns
    $true/$false depending on whether the loss is within the given bounds (loss.py's own --loss_test only
    has an upper one).
#>
# Optional independent endpoint observation, never substituted for FreeDV input.
# No extra client is opened for ordinary local tests unless explicitly requested.
function Start-RxDiagnosticCapture($directory, $device, $mode) {
    if ($env:FREEDV_DIAG_RX_CAPTURE -ne '1') { return $null }
    $capture = $null
    $path = $null
    try {
        $path = Join-Path $directory ("rx-input-$mode-" + [guid]::NewGuid().ToString('N') + '.wav')
        $info = New-Object System.Diagnostics.ProcessStartInfo
        $info.FileName = 'sox.exe'
        $info.WorkingDirectory = $directory
        $info.UseShellExecute = $false
        $info.CreateNoWindow = $true
        # 70 seconds, mono PCM16/48k: about 6.72 MB, separate from test.wav.
        $info.Arguments = "-q --buffer 128000 -t waveaudio `"$device`" -c 1 -r 48000 -b 16 -e signed-integer -t wav `"$path`" trim 0 70"
        $capture = New-Object System.Diagnostics.Process
        $capture.StartInfo = $info
        Start-DiagnosticSoxProcess $capture 'rx-independent'
        try { $capture.PriorityClass = [Diagnostics.ProcessPriorityClass]::BelowNormal } catch {}
        return @{ Process = $capture; Path = $path; Clock = [Diagnostics.Stopwatch]::StartNew();
                  StartedUtc = [DateTime]::UtcNow.ToString('o'); Device = $device }
    } catch {
        Write-SoxDiagnosticNote "Independent RX capture unavailable (functional verdict unchanged): $_"
        if ($path) {
            Write-SoxDiagnosticFile ($path + '.json') (@{ schema = 'freedv-independent-rx-capture';
                status = 'unavailable'; device = $device; error = [string]$_ } | ConvertTo-Json)
        }
        if ($null -ne $capture) {
            try { if (-not $capture.HasExited) { $capture.Kill() }; [void]$capture.WaitForExit(1000) } catch {}
        }
        return $null
    }
}

function Stop-RxDiagnosticCapture($record) {
    if ($null -eq $record) { return }
    try {
        $child = $record.Process
        $naturalExit = $child.HasExited
        if (-not $naturalExit) {
            # No unbounded wait; record interruption rather than masking it.
            if (-not $child.WaitForExit(1000)) { $child.Kill(); [void]$child.WaitForExit(1000) }
        }
        $exited = $child.HasExited
        $cpu = if ($exited) { $child.TotalProcessorTime.TotalMilliseconds } else { $null }
        $file = Get-Item -LiteralPath $record.Path -ErrorAction SilentlyContinue
        @{ schema = 'freedv-independent-rx-capture'; status = $(if ($exited -and $child.ExitCode -eq 0 -and $file -and $file.Length -ge 44 -and $file.Length -le 6724096) { 'completed' } else { 'incomplete' });
           device = $record.Device; file = $record.Path; started_utc = $record.StartedUtc;
           duration_limit_seconds = 70; expected_max_bytes = 6724096; elapsed_ms = $record.Clock.ElapsedMilliseconds;
           cpu_ms = $cpu; size = $(if ($file) { $file.Length } else { 0 });
           sha256 = $(if ($file) { (Get-FileHash -LiteralPath $record.Path -Algorithm SHA256).Hash.ToLowerInvariant() } else { $null });
           naturally_exited_before_cleanup = $naturalExit; process_exited = $exited;
           exit_code = $(if ($exited) { $child.ExitCode } else { $null });
           scope = 'Additional shared endpoint observer; runtime non-interference not established by static review' }
        | ConvertTo-Json | ForEach-Object { Write-SoxDiagnosticFile ($record.Path + '.json') $_ }
    } catch { Write-SoxDiagnosticNote "Independent RX capture cleanup/metadata failed (functional verdict unchanged): $_" }
}

function Invoke-RadeLossAttempt {
    param (
        $current_loc,
        $psi,
        $ComputerToRadioDevice,
        $RadioToComputerDevice,
        $PlaybackFile,
        $PythonBinary,
        $LossMin,
        $LossMax,
        $ModeToTest
    )

    $process = New-Object System.Diagnostics.Process
    $script:lossProcesses.Add($process)
    $process.StartInfo = $psi
    [void]$process.Start()
    $process.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::AboveNormal

    $rxCapture = Start-RxDiagnosticCapture $current_loc $RadioToComputerDevice $ModeToTest
    try {
    Start-Sleep -Milliseconds 4995

    # Play the recorded TX audio back into FreeDV's RX input
    $playPsi = New-Object System.Diagnostics.ProcessStartInfo
    $playPsi.CreateNoWindow = $true
    $playPsi.UseShellExecute = $false
    $playPsi.RedirectStandardError = $false
    $playPsi.RedirectStandardOutput = $false
    $playPsi.FileName = "sox.exe"
    $playPsi.WorkingDirectory = $current_loc
    $quoted_play_device = "`"" + $ComputerToRadioDevice + "`""
    $playPsi.Arguments = @("--buffer 128000 -t wav `"$PlaybackFile`" -t waveaudio $quoted_play_device")

    $playProcess = New-Object System.Diagnostics.Process
    $script:lossProcesses.Add($playProcess)
    $playProcess.StartInfo = $playPsi
    Start-DiagnosticSoxProcess $playProcess "play"

    # Read output from RX run
    $captured = Read-LossProcess $process
    $err_output = $captured.Error
    $output = $captured.Output

    Write-Host "$err_output"
    Write-Host "$output"
    Set-Content -LiteralPath (Join-Path $current_loc "freedv_rx.log") -Encoding utf8 -Value "$err_output`n$output"

    $rxExitCode = $process.ExitCode

    try {
        if (-not $playProcess.HasExited) {
            $playProcess.Kill()
        }
    } catch {
        # Ignore failure as the process may have already exited
    }
    $playProcess.WaitForExit()

    if ($rxExitCode -ne 0) {
        return $false
    }

    foreach ($feature in @("txfeatures.f32", "rxfeatures.f32")) {
        $path = Join-Path $current_loc $feature
        if (-not (Test-Path $path) -or (Get-Item $path).Length -eq 0) {
            Write-Host "Missing or empty feature file: $feature"
            Write-Host "FAIL"
            return $false
        }
    }

    # Compare TX/RX RADE features using loss.py from the radae repo
    $lossPsi = New-Object System.Diagnostics.ProcessStartInfo
    $lossPsi.CreateNoWindow = $true
    $lossPsi.UseShellExecute = $false
    $lossPsi.RedirectStandardError = $true
    $lossPsi.RedirectStandardOutput = $true
    $lossPsi.FileName = $PythonBinary
    $lossPsi.WorkingDirectory = $current_loc
    $lossPsi.Arguments = @("`"$current_loc\rade_loss_src\loss.py`" `"$current_loc\txfeatures.f32`" `"$current_loc\rxfeatures.f32`" --clip_start 100 --clip_end 300")
    if ($ModeToTest -eq "RADEV1") {
        # Keep the original metric's upper-only verdict in addition to checking its exit code.
        $lossPsi.Arguments += " --loss_test " + $LossMax.ToString([cultureinfo]::InvariantCulture)
    }

    $lossProcess = New-Object System.Diagnostics.Process
    $script:lossProcesses.Add($lossProcess)
    $lossProcess.StartInfo = $lossPsi
    [void]$lossProcess.Start()

    $captured = Read-LossProcess $lossProcess
    $loss_output = $captured.Output
    $loss_err = $captured.Error

    Write-Host "$loss_output"
    Write-Host "$loss_err"

    if ($lossProcess.ExitCode -ne 0) {
        Write-Host "FAIL"
        return $false
    }
    if ($ModeToTest -eq "RADEV1") {
        # Stable V1 also required the metric's own positive verdict.
        $lossPasses = @((($loss_output -split "`r?`n") | Where-Object { $_.Contains("PASS") }))
        if ($lossPasses.Count -lt 1) { Write-Host "FAIL"; return $false }
    }
    $m = [regex]::Matches($loss_output, 'loss:\s*(\S+)')
    if ($m.Count -eq 0) {
        Write-Host "No loss figure from loss.py"
        Write-Host "FAIL"
        return $false
    }
    $loss = 0.0
    if (-not [double]::TryParse($m[$m.Count - 1].Groups[1].Value, [Globalization.NumberStyles]::Float,
            [cultureinfo]::InvariantCulture, [ref]$loss) -or $loss -lt 0 -or
            [double]::IsNaN($loss) -or [double]::IsInfinity($loss)) {
        Write-Host "FAIL"
        return $false
    }
    $lossText = $loss.ToString([cultureinfo]::InvariantCulture)
    $boundsText = "{0} to {1}" -f $LossMin.ToString("0.0000", [cultureinfo]::InvariantCulture), $LossMax.ToString("0.0000", [cultureinfo]::InvariantCulture)
    $withinBounds = if ($ModeToTest -eq "RADEV1") { $loss -le $LossMax } else {
        ($loss -ge $LossMin) -and ($loss -le $LossMax)
    }
    if ($withinBounds) {
        Write-Host "Loss $lossText is within $boundsText"
        Write-Host "PASS"
        return $true
    }
    Write-Host "Loss $lossText is outside $boundsText"
    Write-Host "FAIL"
    return $false
    } finally {
        Stop-RxDiagnosticCapture $rxCapture
    }
}

<#
    .Description
    Performs the actual test by cloning the radae test corpus, transmitting a known test file through FreeDV,
    recording the resulting audio, playing it back through FreeDV's RX pipeline, and comparing the TX/RX RADE
    features using loss.py.
#>
function Test-RadeLoss {
    param (
        $RadioToComputerDevice,
        $ComputerToSpeakerDevice,
        $MicrophoneToComputerDevice,
        $ComputerToRadioDevice,
        $BaselineLoss,
        $LossThreshold,
        $ModeToTest,
        $RadeCToolsDir,
        $PythonBinary
    )

    $current_loc = Get-Location

    # Keep the metric/corpus aligned with the reusable baseline, without resetting an existing checkout.
    $radaeCommit = if ($env:RADE_RADAE_COMMIT) { $env:RADE_RADAE_COMMIT } else { "b9abf772ea1ba5c7763904d3492520ac45770420" }
    if ($radaeCommit -notmatch '^[0-9a-f]{40}$') { throw "Invalid radae baseline revision" }
    $corpus = Join-Path $current_loc "rade_loss_src"
    if (-not (Test-Path $corpus)) {
        & git.exe init -q $corpus
        if ($LASTEXITCODE -ne 0) { throw "Could not create loss corpus checkout" }
        & git.exe -C $corpus fetch --depth 1 https://github.com/drowe67/radae.git $radaeCommit
        if ($LASTEXITCODE -ne 0) { throw "Could not fetch loss corpus" }
        & git.exe -C $corpus checkout -q --detach FETCH_HEAD
        if ($LASTEXITCODE -ne 0) { throw "Could not populate loss corpus" }
    }
    & git.exe -C $corpus cat-file -e "${radaeCommit}^{commit}" 2>$null
    if ($LASTEXITCODE -ne 0) {
        & git.exe -C $corpus fetch --depth 1 https://github.com/drowe67/radae.git $radaeCommit
        if ($LASTEXITCODE -ne 0) { throw "Could not fetch baseline corpus revision" }
    }
    & git.exe -C $corpus diff --quiet $radaeCommit -- loss.py wav/all.wav radae
    if ($LASTEXITCODE -ne 0) { throw "rade_loss_src metric/corpus differs from the baseline revision" }
    $env:PYTHONPATH = "$corpus;$env:PYTHONPATH"
    if ((Get-FileHash -LiteralPath (Join-Path $corpus "wav/all.wav") -Algorithm SHA256).Hash.ToLowerInvariant() -ne
            "88cad4597e0b3be99d70ffd216e4f0c0b83fe353017dad369893068260f1fc5a") {
        throw "Loss corpus differs from the approved RADE speech recording"
    }

    # Nothing from an earlier run in this folder may stand in for this one's: with an old rxfeatures.f32
    # left behind, an RX run that wrote nothing would still be measured (against the old file).
    foreach ($stale in @("tx_in.wav", "test.wav", "test_stripped.wav", "txfeatures.f32", "rxfeatures.f32")) {
        Remove-Item -Path (Join-Path $current_loc $stale) -Force -ErrorAction SilentlyContinue
    }

    # Resample test file to 48 kHz. Needed for CI environment to reduce CPU usage.
    & sox.exe "$current_loc\rade_loss_src\wav\all.wav" -r 48000 "$current_loc\tx_in.wav"
    if ($LASTEXITCODE -ne 0) { throw "Could not resample test input" }

    # Preserve the two parents' different acceptance policies.
    if ($ModeToTest -eq "RADEV1" -and $LossThreshold -gt 0) {
        $LossMin = 0.0
        $LossMax = $LossThreshold
        $baselineSource = "supplied via -LossThreshold"
    } else {
        if ($BaselineLoss -gt 0) {
            $baselineSource = "supplied via -BaselineLoss"
        } else {
            $BaselineLoss = Get-RadeBaselineLoss -current_loc $current_loc -RadeCToolsDir $RadeCToolsDir -PythonBinary $PythonBinary -ModeToTest $ModeToTest
            $baselineSource = "rade_tx_wav/rade_rx_wav"
        }
        if ($null -eq $BaselineLoss) {
            if ($ModeToTest -eq "RADEV2") {
                Write-Host "Could not compute the mandatory RADEV2 software baseline"
                Write-Host "FAIL"
                return $false
            }
            $LossMin = 0.0
            $LossMax = $FallbackLossThreshold
            $baselineSource = "existing RADEV1 local fallback"
            Write-Host "WARNING: could not compute RADEV1 baseline; using fallback threshold $FallbackLossThreshold"
        } elseif ($ModeToTest -eq "RADEV1") {
            $LossMin = 0.0
            $LossMax = [math]::Round($BaselineLoss * $RadeV1ThresholdMultiplier, 4)
        } else {
            $LossMin = $BaselineLoss * (1 - $LossTolerance)
            $LossMax = $BaselineLoss * (1 + $LossTolerance)
        }
    }
    if ($ModeToTest -eq "RADEV1") {
        Write-Host ("RADE loss threshold: {0} ({1})" -f $LossMax.ToString([cultureinfo]::InvariantCulture), $baselineSource)
    } else {
        Write-Host ("RADE loss baseline: {0} ({1})" -f $BaselineLoss.ToString([cultureinfo]::InvariantCulture), $baselineSource)
        Write-Host ("RADE loss bounds: {0} to {1} (baseline +/- {2})" -f $LossMin.ToString("0.0000", [cultureinfo]::InvariantCulture), $LossMax.ToString("0.0000", [cultureinfo]::InvariantCulture), $LossTolerance.ToString([cultureinfo]::InvariantCulture))
    }

    # Generate new conf
    $conf_tmpl = Get-Content "$current_loc\freedv-ctest-loss.conf.tmpl"
    $conf_tmpl = $conf_tmpl.Replace("@FREEDV_RADIO_TO_COMPUTER_DEVICE@", $RadioToComputerDevice)
    $conf_tmpl = $conf_tmpl.Replace("@FREEDV_COMPUTER_TO_RADIO_DEVICE@", $ComputerToRadioDevice)
    $conf_tmpl = $conf_tmpl.Replace("@FREEDV_MICROPHONE_TO_COMPUTER_DEVICE@", $MicrophoneToComputerDevice)
    $conf_tmpl = $conf_tmpl.Replace("@FREEDV_COMPUTER_TO_SPEAKER_DEVICE@", $ComputerToSpeakerDevice)
    $tmp_file = New-TemporaryFile
    $conf_tmpl | Set-Content -Path $tmp_file.FullName
    $quoted_tmp_filename = "`"" + $tmp_file.FullName + "`""

    # Start recording FreeDV's TX output
    $recordPsi = New-Object System.Diagnostics.ProcessStartInfo
    $recordPsi.CreateNoWindow = $true
    $recordPsi.UseShellExecute = $false
    $recordPsi.RedirectStandardError = $false
    $recordPsi.RedirectStandardOutput = $false
    $recordPsi.FileName = "sox.exe"
    $recordPsi.WorkingDirectory = $current_loc
    $quoted_record_device = "`"" + $RadioToComputerDevice + "`""
    $recordPsi.Arguments = @("--buffer 128000 -t waveaudio $quoted_record_device -c 1 -t wav -r 48000 -b 16 -e signed-integer `"$current_loc\test.wav`"")

    $recordProcess = New-Object System.Diagnostics.Process
    $script:lossProcesses.Add($recordProcess)
    $recordProcess.StartInfo = $recordPsi
    Start-DiagnosticSoxProcess $recordProcess "record"

    # Start freedv.exe in TX mode
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $psi.RedirectStandardError = $true
    $psi.RedirectStandardOutput = $true
    $psi.FileName = "$current_loc\freedv.exe"
    $psi.WorkingDirectory = $current_loc
    $psi.Arguments = @("/f $quoted_tmp_filename /ut tx /utmode $ModeToTest /txfile `"$current_loc\tx_in.wav`" /txfeaturefile `"$current_loc\txfeatures.f32`"")

    $process = New-Object System.Diagnostics.Process
    $script:lossProcesses.Add($process)
    $process.StartInfo = $psi
    [void]$process.Start()
    $process.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::AboveNormal

    # Read output from TX run
    $captured = Read-LossProcess $process
    $err_output = $captured.Error
    $output = $captured.Output

    Write-Host "$err_output"
    Write-Host "$output"
    Set-Content -LiteralPath (Join-Path $current_loc "freedv_tx.log") -Encoding utf8 -Value "$err_output`n$output"

    $txExitCode = $process.ExitCode

    # Stop recording
    try {
        $recordProcess.Kill()
    } catch {
        # Ignore failure as the process may have already exited
    }
    $recordProcess.WaitForExit()

    if (-not (Test-Path "$current_loc\test.wav") -or
            (Get-Item "$current_loc\test.wav").Length -eq 0) { throw "Missing TX recording" }
    if ($txExitCode -ne 0) {
        return $false
    }

    # Workaround/performance improvement: strip silence at beginning and end of recording
    # As well as reducing the amount of audio that needs to be played back, it also helps
    # ensure we don't accidentally run into a potential RADEV2 bug (https://github.com/freedv/rade_c/issues/8)
    # Note: commands adapted from https://digitalcardboard.com/blog/2009/08/25/the-sox-of-silence/
    try {
        [IO.File]::Copy("$current_loc\test.wav", "$current_loc\test-original.wav", $true)
    } catch {
        Write-SoxDiagnosticNote "Could not preserve the original TX recording: $_"
    }
    $recordPsi.Arguments = @("test.wav test_stripped.wav silence 1 0.1 1% reverse")
    $stripProcess = New-Object System.Diagnostics.Process
    $script:lossProcesses.Add($stripProcess)
    $stripProcess.StartInfo = $recordPsi
    Start-DiagnosticSoxProcess $stripProcess "trim"
    $stripProcess.WaitForExit()
    if ($stripProcess.ExitCode -ne 0) { throw "Could not trim TX recording" }

    $recordPsi.Arguments = @("test_stripped.wav test.wav silence 1 0.1 1% reverse")
    $stripProcess = New-Object System.Diagnostics.Process
    $script:lossProcesses.Add($stripProcess)
    $stripProcess.StartInfo = $recordPsi
    Start-DiagnosticSoxProcess $stripProcess "trim"
    $stripProcess.WaitForExit()
    if ($stripProcess.ExitCode -ne 0) { throw "Could not trim TX recording" }

    # Restart FreeDV in RX mode, reading live from the sound card so that any dropouts introduced by the
    # real audio path get captured in the RX feature file (mirrors test/test_rade_loss.sh).
    $psi.Arguments = @("/f $quoted_tmp_filename /ut rx /utmode $ModeToTest /txtime 70 /rxfeaturefile `"$current_loc\rxfeatures.f32`"")

    $passed = Invoke-RadeLossAttempt -current_loc $current_loc -psi $psi -ComputerToRadioDevice $ComputerToRadioDevice -RadioToComputerDevice $RadioToComputerDevice -PlaybackFile "$current_loc\test.wav" -PythonBinary $PythonBinary -LossMin $LossMin -LossMax $LossMax -ModeToTest $ModeToTest

    return $passed
}

$passes = 0
$fails = 0

try {
    $result = Test-RadeLoss `
        -RadioToComputerDevice $RadioToComputerDevice `
        -ComputerToSpeakerDevice $ComputerToSpeakerDevice `
        -MicrophoneToComputerDevice $MicrophoneToComputerDevice `
        -ComputerToRadioDevice $ComputerToRadioDevice `
        -BaselineLoss $BaselineLoss `
        -LossThreshold $LossThreshold `
        -ModeToTest $ModeToTest `
        -RadeCToolsDir $RadeCToolsDir `
        -PythonBinary $PythonBinary
} catch {
    Write-Host $_
    Write-Host "FAIL"
    $result = $false
} finally {
    Save-SoxDiagnostics
    foreach ($child in $script:lossProcesses) {
        try {
            if (-not $child.HasExited) { $child.Kill() }
            $child.WaitForExit()
        } catch {}
        $child.Dispose()
    }
}
if ($result -eq $true)
{
    $passes++
}
else
{
    $fails++
}

Write-Host "RADE Loss - Mode: $ModeToTest, Passed: $passes, Failures: $fails"

if ($fails -gt 0) {
    throw "Test failed"
    exit 1
}
