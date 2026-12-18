#!/bin/bash

set -eo pipefail

# Determine sox driver to use for recording/playback
OPERATING_SYSTEM=`uname`
if [ "$OPERATING_SYSTEM" == "Darwin" ]; then
    SOX_DRIVER=coreaudio
    FREEDV_BINARY=${FREEDV_BINARY:-src/FreeDV.app/Contents/MacOS/FreeDV}
else
    SOX_DRIVER=alsa
    FREEDV_BINARY=${FREEDV_BINARY:-src/freedv}
fi
PYTHON_BINARY=${PYTHON_BINARY:-python3}

SCRIPTPATH="$( cd -- "$(dirname "$0")" >/dev/null 2>&1 ; pwd -P )"
source "$SCRIPTPATH/virtual_audio_common.sh"
echo "RADE loss mode: $RADE_TEST_MODE"
mode_flags=()
if [ "$RADE_TEST_MODE" = RADEV2 ]; then mode_flags=(--v2); fi
# Select the explicitly mode-bound CI output; reject unlabeled generic references.
reference_name="RADE_BASELINE_LOSS_$RADE_TEST_MODE"
if [ "${!reference_name+x}" = x ]; then
    RADE_BASELINE_LOSS=${!reference_name}
    identity_name="RADE_BASELINE_MODE_$RADE_TEST_MODE"
    RADE_BASELINE_MODE=${!identity_name:-}
fi
if [ "${RADE_BASELINE_LOSS+x}" = x ] && [ "${RADE_BASELINE_MODE:-}" != "$RADE_TEST_MODE" ]; then
    echo "FAIL: missing or mismatched baseline waveform identity" >&2
    exit 1
fi

FREEDV_RADIO_TO_COMPUTER_DEVICE="${FREEDV_RADIO_TO_COMPUTER_DEVICE:-FreeDV_Radio_To_Computer}"
FREEDV_COMPUTER_TO_SPEAKER_DEVICE="${FREEDV_COMPUTER_TO_SPEAKER_DEVICE:-FreeDV_Computer_To_Speaker}"
FREEDV_MICROPHONE_TO_COMPUTER_DEVICE="${FREEDV_MICROPHONE_TO_COMPUTER_DEVICE:-FreeDV_Microphone_To_Computer}"
FREEDV_COMPUTER_TO_RADIO_DEVICE="${FREEDV_COMPUTER_TO_RADIO_DEVICE:-FreeDV_Computer_To_Radio}"

# Automated script to help find audio dropouts.
# NOTE: this must be run from "build_*". Also assumes PulseAudio/pipewire or macOS Core Audio,
# does not work in Windows.
create_virtual_audio_cables

# Determine correct record device to retrieve TX data
FREEDV_CONF_FILE=freedv-ctest-loss.conf

PLAY_DEVICE="$FREEDV_RADIO_TO_COMPUTER_DEVICE"
if [ "$OPERATING_SYSTEM" == "Linux" ]; then
    REC_DEVICE="$FREEDV_COMPUTER_TO_RADIO_DEVICE.monitor"
else
    REC_DEVICE="$FREEDV_COMPUTER_TO_RADIO_DEVICE"
fi

# Generate config file
if [ "$FREEDV_RADIO_TO_COMPUTER_DEVICE" == "FreeDV_Radio_To_Computer" ] && [ "$OPERATING_SYSTEM" == "Linux" ]; then
    sed "s/@FREEDV_RADIO_TO_COMPUTER_DEVICE@/$FREEDV_RADIO_TO_COMPUTER_DEVICE.monitor/g" "$SCRIPTPATH/$FREEDV_CONF_FILE.tmpl" > "$(pwd)/$FREEDV_CONF_FILE"
else
    sed "s/@FREEDV_RADIO_TO_COMPUTER_DEVICE@/$FREEDV_RADIO_TO_COMPUTER_DEVICE/g" "$SCRIPTPATH/$FREEDV_CONF_FILE.tmpl" > "$(pwd)/$FREEDV_CONF_FILE"
fi

sed "s/@FREEDV_COMPUTER_TO_RADIO_DEVICE@/$FREEDV_COMPUTER_TO_RADIO_DEVICE/g" "$(pwd)/$FREEDV_CONF_FILE" > "$(pwd)/$FREEDV_CONF_FILE.tmp"
mv "$(pwd)/$FREEDV_CONF_FILE.tmp" "$(pwd)/$FREEDV_CONF_FILE"
sed "s/@FREEDV_COMPUTER_TO_SPEAKER_DEVICE@/$FREEDV_COMPUTER_TO_SPEAKER_DEVICE/g" "$(pwd)/$FREEDV_CONF_FILE" > "$(pwd)/$FREEDV_CONF_FILE.tmp"
mv "$(pwd)/$FREEDV_CONF_FILE.tmp" "$(pwd)/$FREEDV_CONF_FILE"

if [ "$FREEDV_MICROPHONE_TO_COMPUTER_DEVICE" == "FreeDV_Microphone_To_Computer" ] && [ "$OPERATING_SYSTEM" == "Linux" ]; then
    sed "s/@FREEDV_MICROPHONE_TO_COMPUTER_DEVICE@/$FREEDV_MICROPHONE_TO_COMPUTER_DEVICE.monitor/g" "$(pwd)/$FREEDV_CONF_FILE" > "$(pwd)/$FREEDV_CONF_FILE.tmp"
else
    sed "s/@FREEDV_MICROPHONE_TO_COMPUTER_DEVICE@/$FREEDV_MICROPHONE_TO_COMPUTER_DEVICE/g" "$(pwd)/$FREEDV_CONF_FILE" > "$(pwd)/$FREEDV_CONF_FILE.tmp"
fi
mv "$(pwd)/$FREEDV_CONF_FILE.tmp" "$(pwd)/$FREEDV_CONF_FILE"

fail() { echo "$*" >&2; echo "FAIL"; exit 1; }

# Parse the entire numeric token, rejecting NaN, infinity and numeric prefixes.
loss_value() {
    "$PYTHON_BINARY" - "$1" <<'PYNUM'
import math, re, sys
with open(sys.argv[1], encoding="utf-8", errors="replace") as stream:
    values = re.findall(r"\bloss:\s*(\S+)", stream.read())
if not values:
    raise SystemExit("No loss figure from loss.py")
try:
    value = float(values[-1])
except ValueError:
    raise SystemExit("Invalid loss figure from loss.py")
if not math.isfinite(value) or value < 0:
    raise SystemExit("Non-finite or negative loss figure")
print(value)
PYNUM
}

# Use the same corpus and Python metric implementation as the reusable baseline.
RADAE_COMMIT="${RADE_RADAE_COMMIT:-b9abf772ea1ba5c7763904d3492520ac45770420}"
[[ "$RADAE_COMMIT" =~ ^[0-9a-f]{40}$ ]] || fail "Invalid radae revision"
if [ ! -d rade_loss_src ]; then
    git init -q rade_loss_src
    git -C rade_loss_src fetch --depth 1 https://github.com/drowe67/radae.git "$RADAE_COMMIT"
    git -C rade_loss_src checkout -q --detach FETCH_HEAD
fi
if ! git -C rade_loss_src cat-file -e "$RADAE_COMMIT^{commit}" 2>/dev/null; then
    git -C rade_loss_src fetch --depth 1 https://github.com/drowe67/radae.git "$RADAE_COMMIT"
fi
# Do not reset an existing checkout. Reject incompatible metric/corpus files.
git -C rade_loss_src diff --quiet "$RADAE_COMMIT" -- loss.py wav/all.wav radae ||
    fail "rade_loss_src metric/corpus differs from the pinned baseline revision"
"$PYTHON_BINARY" - "$PWD/rade_loss_src/wav/all.wav" <<'PYCORPUS'
import hashlib, pathlib, sys
if hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest() != "88cad4597e0b3be99d70ffd216e4f0c0b83fe353017dad369893068260f1fc5a":
    raise SystemExit("Required loss corpus failed SHA256 verification")
PYCORPUS
export PYTHONPATH="$PWD/rade_loss_src${PYTHONPATH:+:$PYTHONPATH}"
rm -f tx_in.wav test.wav test_stripped.wav txfeatures.f32 rxfeatures.f32 rxfeatures2.f32
sox "$PWD/rade_loss_src/wav/all.wav" -r 48000 "$PWD/tx_in.wav"

# Policies remain platform/mode specific. Unix V1 uses its existing fixed
# 0.15 upper limit with loss.py's default window and file decode. Unix V2
# compares the live-audio round trip with its mandatory same-mode software
# reference, clipped at 100/300 and bounded symmetrically by +/-10%.
# The mode, reference (where applicable), policy and verdict are logged for
# rade_verification_report.sh. Windows has its own distinct V1 policy.
LOSS_TOLERANCE=0.10

# Locate rade_tx_wav / rade_rx_wav from the rade_c build. Overridable via
# RADE_C_TOOLS_DIR for unusual layouts.
if [ -z "$RADE_C_TOOLS_DIR" ]; then
    for candidate in \
        "$(pwd)/_deps/freedv_backend-build/rade_build/src" \
        "$(pwd)"/build*/_deps/freedv_backend-build/rade_build/src; do
        if [ -x "$candidate/rade_tx_wav" ] && [ -x "$candidate/rade_rx_wav" ]; then
            RADE_C_TOOLS_DIR="$candidate"
            break
        fi
    done
fi
if [ -z "$RADE_C_TOOLS_DIR" ] || [ ! -x "$RADE_C_TOOLS_DIR/rade_tx_wav" ]; then
    RADE_TX_WAV_FOUND=$(find "$(pwd)" -name rade_tx_wav -type f 2>/dev/null | head -1)
    if [ -n "$RADE_TX_WAV_FOUND" ]; then
        RADE_C_TOOLS_DIR="$(dirname "$RADE_TX_WAV_FOUND")"
    fi
fi

# Run all.wav through the rade_c software-only TX/RX path and print its loss (the baseline).
# Runs in a subshell so the library-path exports don't leak into the FreeDV runs below.
compute_baseline_loss () (
    all_wav="$(pwd)/rade_loss_src/wav/all.wav"
    tx_wav="$RADE_C_TOOLS_DIR/rade_tx_wav"
    rx_wav="$RADE_C_TOOLS_DIR/rade_rx_wav"

    [ -f "$all_wav" ] || { echo "baseline: $all_wav not found" >&2; return 1; }
    if [ ! -x "$tx_wav" ] || [ ! -x "$rx_wav" ]; then
        echo "baseline: rade_tx_wav/rade_rx_wav not found (set RADE_C_TOOLS_DIR)" >&2
        return 1
    fi

    # rade_tx_wav requires 16 kHz mono 16-bit PCM; all.wav already is, but
    # normalise defensively in case the test corpus changes.
    sox "$all_wav" -r 16000 -c 1 -b 16 -e signed-integer "$(pwd)/baseline_in.wav" || return 1

    # librade sits next to the tools; make sure the loader can find it.
    export LD_LIBRARY_PATH="$RADE_C_TOOLS_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export DYLD_LIBRARY_PATH="$RADE_C_TOOLS_DIR${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"

    # Reference tools and FreeDV must use the same waveform.
    "$tx_wav" "${mode_flags[@]}" -f "$(pwd)/baseline_txfeatures.f32" "$(pwd)/baseline_in.wav" "$(pwd)/baseline_tx.wav" >baseline_tx.log 2>&1 \
        || { cat baseline_tx.log >&2; return 1; }
    "$rx_wav" "${mode_flags[@]}" -f "$(pwd)/baseline_rxfeatures.f32" "$(pwd)/baseline_tx.wav" "$(pwd)/baseline_decoded.wav" >baseline_rx.log 2>&1 \
        || { cat baseline_rx.log >&2; return 1; }

    baseline_output=$("$PYTHON_BINARY" "$(pwd)/rade_loss_src/loss.py" \
        "$(pwd)/baseline_txfeatures.f32" "$(pwd)/baseline_rxfeatures.f32" \
        --clip_start 100 --clip_end 300 2>&1) || { echo "$baseline_output" >&2; return 1; }
    echo "software-only baseline: $baseline_output" >&2

    printf "%s\n" "$baseline_output" > baseline_loss.log
    loss_value baseline_loss.log
)

if [ "$RADE_TEST_MODE" = RADEV1 ]; then
    # Preserve stable Unix acceptance, independently of Windows V1 and Unix V2.
    # This is the full/default loss.py window, not the V2 clipped comparison.
    LOSS_MIN=0
    LOSS_MAX=0.15
    metric_args=(--loss_test 0.15)
    echo "RADE loss threshold: 0.15 (existing Unix RADEV1 upper-only policy; default metric window)"
else
    metric_args=(--clip_start 100 --clip_end 300)
    if [ "${RADE_BASELINE_LOSS+x}" = x ]; then
        BASELINE_LOSS=$RADE_BASELINE_LOSS
        BASELINE_SOURCE="supplied via RADE_BASELINE_LOSS"
    else
        BASELINE_LOSS=$(compute_baseline_loss) || fail "Cannot compute the mandatory software baseline"
        BASELINE_SOURCE="rade_tx_wav/rade_rx_wav in $RADE_C_TOOLS_DIR"
    fi
    LOSS_BOUNDS=$("$PYTHON_BINARY" - "$BASELINE_LOSS" <<'PYBOUNDS'
import math, sys
try:
    baseline = float(sys.argv[1])
except ValueError:
    raise SystemExit("Invalid baseline")
if not math.isfinite(baseline) or baseline <= 0:
    raise SystemExit("Baseline must be finite and positive")
print(baseline * 0.90, baseline * 1.10)
PYBOUNDS
    ) || fail "Invalid RADE software baseline: '$BASELINE_LOSS'"
    LOSS_MIN=${LOSS_BOUNDS% *}
    LOSS_MAX=${LOSS_BOUNDS#* }
    echo "RADE loss baseline: $BASELINE_LOSS ($BASELINE_SOURCE)"
    echo "RADE loss bounds: $LOSS_MIN to $LOSS_MAX (baseline +/- $LOSS_TOLERANCE)"
fi

# Capture only this modem's output here; CI tees the whole script separately.
if [ "$OPERATING_SYSTEM" == "Linux" ]; then
    parecord --latency-msec=20 --channels=1 --file-format=wav --device "$REC_DEVICE" --rate 48000 --format s16le test.wav &
else
    sox --buffer 128000 -t "$SOX_DRIVER" "$REC_DEVICE" -c 1 -t wav -r 48000 -b 16 -e signed-integer test.wav >/dev/null 2>&1 &
fi
RECORD_PID=$!
"$FREEDV_BINARY" ${FREEDV_EXTRA_ARG:+"$FREEDV_EXTRA_ARG"} -f "$PWD/$FREEDV_CONF_FILE" -ut tx -utmode "$RADE_TEST_MODE" \
    -txfile "$PWD/tx_in.wav" -txfeaturefile "$PWD/txfeatures.f32" > >(tee freedv_tx.log) 2>&1 &
FDV_PID=$!
if wait "$FDV_PID"; then tx_status=0; else tx_status=$?; fi
FDV_PID=
kill -0 "$RECORD_PID" 2>/dev/null || fail "Recorder exited before TX completed"
kill "$RECORD_PID"
wait "$RECORD_PID" 2>/dev/null || true
RECORD_PID=
[ "$tx_status" -eq 0 ] || fail "FreeDV TX exited with status $tx_status"
[ -s txfeatures.f32 ] && [ -s test.wav ] || fail "TX features or recording missing"
# Trim leading/trailing silence without changing the recorded signal between them.
if [ "$RADE_TEST_MODE" = RADEV2 ]; then
    sox test.wav test_stripped.wav silence 1 0.1 1% reverse
    sox test_stripped.wav test.wav silence 1 0.1 1% reverse
fi

if [ "$RADE_TEST_MODE" = RADEV1 ]; then
    # Stable Unix V1 measures file playback through the receive pipeline.
    "$FREEDV_BINARY" ${FREEDV_EXTRA_ARG:+"$FREEDV_EXTRA_ARG"} -f "$PWD/$FREEDV_CONF_FILE" -ut rx -utmode "$RADE_TEST_MODE" \
        -rxfile "$PWD/test.wav" -rxfeaturefile "$PWD/rxfeatures.f32" > >(tee freedv_rx.log) 2>&1 &
    FDV_PID=$!
    if wait "$FDV_PID"; then rx_status=0; else rx_status=$?; fi
    FDV_PID=
else
    "$FREEDV_BINARY" ${FREEDV_EXTRA_ARG:+"$FREEDV_EXTRA_ARG"} -f "$PWD/$FREEDV_CONF_FILE" -ut rx -utmode "$RADE_TEST_MODE" \
        -txtime 70 -rxfeaturefile "$PWD/rxfeatures.f32" > >(tee freedv_rx.log) 2>&1 &
    FDV_PID=$!
    sleep 5
    if [ "$OPERATING_SYSTEM" == "Linux" ]; then
        paplay --file-format=wav --device "$PLAY_DEVICE" test.wav &
    else
        sox --buffer 128000 -t wav test.wav -t "$SOX_DRIVER" "$PLAY_DEVICE" >/dev/null 2>&1 &
    fi
    PLAY_PID=$!
    if wait "$FDV_PID"; then rx_status=0; else rx_status=$?; fi
    FDV_PID=
    kill "$PLAY_PID" 2>/dev/null || true
    wait "$PLAY_PID" 2>/dev/null || true
    PLAY_PID=
fi
primary_status=1
if [ "$rx_status" -ne 0 ]; then
    echo "FreeDV RX exited with status $rx_status" >&2
elif [ ! -s rxfeatures.f32 ]; then
    echo "RX feature file missing" >&2
elif "$PYTHON_BINARY" "$PWD/rade_loss_src/loss.py" txfeatures.f32 rxfeatures.f32 "${metric_args[@]}" > loss.log 2>&1; then
    cat loss.log
    if LOSS=$(loss_value loss.log) && { [ "$RADE_TEST_MODE" = RADEV2 ] || grep -q "PASS" loss.log; }; then
        if "$PYTHON_BINARY" - "$LOSS" "$LOSS_MIN" "$LOSS_MAX" <<'PYCHECK'
import sys
loss, low, high = map(float, sys.argv[1:])
raise SystemExit(0 if low <= loss <= high else 1)
PYCHECK
        then
            echo "Loss $LOSS is within $LOSS_MIN to $LOSS_MAX"
            primary_status=0
        else
            echo "Loss $LOSS is outside $LOSS_MIN to $LOSS_MAX"
        fi
    fi
else
    cat loss.log
    echo "loss.py failed" >&2
fi

if [ "$primary_status" -ne 0 ]; then
    echo "----- Diagnostic secondary decode (not part of acceptance) -----"
    # Keep the original loss and verdict, even if this diagnostic succeeds.
    "$FREEDV_BINARY" ${FREEDV_EXTRA_ARG:+"$FREEDV_EXTRA_ARG"} -f "$PWD/$FREEDV_CONF_FILE" -ut rx -utmode "$RADE_TEST_MODE" \
        -rxfile "$PWD/test.wav" -rxfeaturefile "$PWD/rxfeatures2.f32" > rx2.log 2>&1 &
    FDV_PID=$!
    if wait "$FDV_PID"; then diagnostic_status=0; else diagnostic_status=$?; fi
    FDV_PID=
    grep -E "Sync changed|Sound card FIFOs" rx2.log || true
    if [ "$diagnostic_status" -eq 0 ] && [ -s rxfeatures2.f32 ]; then
        "$PYTHON_BINARY" "$PWD/rade_loss_src/loss.py" txfeatures.f32 rxfeatures2.f32 "${metric_args[@]}" > loss_secondary.log 2>&1 || true
        sed 's/^/second decode: /; s/PASS/OK/g; s/FAIL/BAD/g' loss_secondary.log
    fi
    echo "FAIL"
else
    echo "PASS"
fi
exit "$primary_status"
