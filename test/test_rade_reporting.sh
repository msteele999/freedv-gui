#!/bin/bash

# Determine sox driver to use for recording/playback
OPERATING_SYSTEM=`uname`
if [ "$OPERATING_SYSTEM" == "Darwin" ]; then
    SOX_DRIVER=coreaudio
    FREEDV_BINARY=${FREEDV_BINARY:-src/FreeDV.app/Contents/MacOS/FreeDV}
else
    SOX_DRIVER=alsa
    FREEDV_BINARY=${FREEDV_BINARY:-src/freedv}
fi

SCRIPTPATH="$( cd -- "$(dirname "$0")" >/dev/null 2>&1 ; pwd -P )"
RADE_CHANNEL=${1:-clean}
source "$SCRIPTPATH/virtual_audio_common.sh"
set -o pipefail
fail() { echo "FAIL: $*" >&2; exit 1; }
echo "RADE reporting mode: $RADE_TEST_MODE ($RADE_CHANNEL)"
case "$RADE_CHANNEL" in clean|awgn|mpp) ;; *) fail "Invalid reporting channel" ;; esac

FREEDV_RADIO_TO_COMPUTER_DEVICE="${FREEDV_RADIO_TO_COMPUTER_DEVICE:-FreeDV_Radio_To_Computer}"
FREEDV_COMPUTER_TO_SPEAKER_DEVICE="${FREEDV_COMPUTER_TO_SPEAKER_DEVICE:-FreeDV_Computer_To_Speaker}"
FREEDV_MICROPHONE_TO_COMPUTER_DEVICE="${FREEDV_MICROPHONE_TO_COMPUTER_DEVICE:-FreeDV_Microphone_To_Computer}"
FREEDV_COMPUTER_TO_RADIO_DEVICE="${FREEDV_COMPUTER_TO_RADIO_DEVICE:-FreeDV_Computer_To_Radio}"

# Test-only channel simulator, not a production FreeDV dependency. This
# revision creates ch only with HF_DATA=ON (UNITTEST remains OFF).
CODEC2_TEST_COMMIT=e39d3f90b64ab2273fc292034e23a773ad026355
CODEC2_TEST_SOURCE="$PWD/codec2"
CODEC2_TEST_BUILD="$CODEC2_TEST_SOURCE/build_linux"
CH_BINARY="$CODEC2_TEST_BUILD/src/ch"
if [ ! -e "$CODEC2_TEST_SOURCE" ] && [ ! -L "$CODEC2_TEST_SOURCE" ]; then
    git clone --no-checkout https://github.com/drowe67/codec2.git "$CODEC2_TEST_SOURCE" ||
        fail "Cannot clone test-only Codec2 into $CODEC2_TEST_SOURCE"
    git -C "$CODEC2_TEST_SOURCE" checkout --detach "$CODEC2_TEST_COMMIT" ||
        fail "Cannot select approved test-only Codec2 revision $CODEC2_TEST_COMMIT"
fi
# Never reset or silently repurpose an existing checkout, including partial clones.
[ -e "$CODEC2_TEST_SOURCE/.git" ] ||
    fail "Not a Codec2 Git checkout: $CODEC2_TEST_SOURCE; move the incomplete helper aside after inspection"
codec2_head=$(git -C "$CODEC2_TEST_SOURCE" rev-parse --verify HEAD) ||
    fail "Cannot read test-only Codec2 revision in $CODEC2_TEST_SOURCE"
[ "$codec2_head" = "$CODEC2_TEST_COMMIT" ] ||
    fail "Test-only Codec2 is $codec2_head, expected $CODEC2_TEST_COMMIT; review the cache and move it aside rather than resetting it"
codec2_changes=$(git -C "$CODEC2_TEST_SOURCE" status --porcelain --untracked-files=no) ||
    fail "Cannot inspect test-only Codec2 source integrity"
[ -z "$codec2_changes" ] ||
    fail "Test-only Codec2 has tracked changes in $CODEC2_TEST_SOURCE: $codec2_changes"
echo "Test-only Codec2: $codec2_head ($CODEC2_TEST_SOURCE)"
# Reconfigure/rebuild incrementally even when the directory exists: its mere
# presence doesn't establish a completed build or the required HF_DATA setting.
cmake -S "$CODEC2_TEST_SOURCE" -B "$CODEC2_TEST_BUILD" -DHF_DATA=ON -DUNITTEST=OFF ||
    fail "Cannot configure ch in $CODEC2_TEST_BUILD; inspect CMake's error and move an incompatible build cache aside"
cmake --build "$CODEC2_TEST_BUILD" --target ch ||
    fail "Cannot build the required channel simulator in $CODEC2_TEST_BUILD"
[ -f "$CH_BINARY" ] && [ -x "$CH_BINARY" ] ||
    fail "Required channel simulator is missing or not executable: $CH_BINARY"

# Automated script to help find audio dropouts.
# NOTE: this must be run from "build_*". Also assumes PulseAudio/pipewire or macOS Core Audio,
# does not work in Windows.
create_virtual_audio_cables

# Determine correct record device to retrieve TX data
if [ "$1" == "mpp" ]; then
    FREEDV_CONF_FILE=freedv-ctest-reporting-mpp.conf 
else
    FREEDV_CONF_FILE=freedv-ctest-reporting.conf 
fi

if [ "$OPERATING_SYSTEM" == "Linux" ]; then
    REC_DEVICE="$FREEDV_COMPUTER_TO_RADIO_DEVICE.monitor"
else
    REC_DEVICE="$FREEDV_COMPUTER_TO_RADIO_DEVICE"
fi

# Generate config file
if [ "$FREEDV_RADIO_TO_COMPUTER_DEVICE" == "FreeDV_Radio_To_Computer" ] && [ "$OPERATING_SYSTEM" == "Linux" ]; then
    sed "s/@FREEDV_RADIO_TO_COMPUTER_DEVICE@/$FREEDV_RADIO_TO_COMPUTER_DEVICE.monitor/g" $SCRIPTPATH/$FREEDV_CONF_FILE.tmpl > $(pwd)/$FREEDV_CONF_FILE
else
    sed "s/@FREEDV_RADIO_TO_COMPUTER_DEVICE@/$FREEDV_RADIO_TO_COMPUTER_DEVICE/g" $SCRIPTPATH/$FREEDV_CONF_FILE.tmpl > $(pwd)/$FREEDV_CONF_FILE
fi

sed "s/@FREEDV_COMPUTER_TO_RADIO_DEVICE@/$FREEDV_COMPUTER_TO_RADIO_DEVICE/g" $(pwd)/$FREEDV_CONF_FILE > $(pwd)/$FREEDV_CONF_FILE.tmp
mv $(pwd)/$FREEDV_CONF_FILE.tmp $(pwd)/$FREEDV_CONF_FILE
sed "s/@FREEDV_COMPUTER_TO_SPEAKER_DEVICE@/$FREEDV_COMPUTER_TO_SPEAKER_DEVICE/g" $(pwd)/$FREEDV_CONF_FILE > $(pwd)/$FREEDV_CONF_FILE.tmp
mv $(pwd)/$FREEDV_CONF_FILE.tmp $(pwd)/$FREEDV_CONF_FILE

if [ "$FREEDV_MICROPHONE_TO_COMPUTER_DEVICE" == "FreeDV_Microphone_To_Computer" ] && [ "$OPERATING_SYSTEM" == "Linux" ]; then
    sed "s/@FREEDV_MICROPHONE_TO_COMPUTER_DEVICE@/$FREEDV_MICROPHONE_TO_COMPUTER_DEVICE.monitor/g" $(pwd)/$FREEDV_CONF_FILE > $(pwd)/$FREEDV_CONF_FILE.tmp
else
    sed "s/@FREEDV_MICROPHONE_TO_COMPUTER_DEVICE@/$FREEDV_MICROPHONE_TO_COMPUTER_DEVICE/g" $(pwd)/$FREEDV_CONF_FILE > $(pwd)/$FREEDV_CONF_FILE.tmp
fi
mv $(pwd)/$FREEDV_CONF_FILE.tmp $(pwd)/$FREEDV_CONF_FILE

# Start recording
if [ "$OPERATING_SYSTEM" == "Linux" ]; then
    # Keep parecord's buffer small. By default it asks for a very large one, and on
    # PipeWire the recording then lagged 1-1.7 s behind; parecord is killed as soon as
    # FreeDV exits (below), so whatever was still buffered -- the end of the last over,
    # including the EOO frame carrying the callsign -- was lost.
    parecord --latency-msec=20 --channels=1 --file-format=wav --rate 48000 --device "$REC_DEVICE" --format s16le test.wav &
else
    sox --buffer 32768 -t $SOX_DRIVER "$REC_DEVICE" -c 1 -t wav -r 48000 -b 16 -e signed-integer test.wav >/dev/null 2>&1 &
fi
RECORD_PID=$!

# Make sure prerequisites are available
if [ ! -d $(pwd)/rade_src ]; then
    git clone https://github.com/drowe67/radae $(pwd)/rade_src || fail "Missing required speech corpus"
fi

speech="$PWD/rade_src/wav/all.wav"
TX_ARGS="-txtime 30 -txattempts 1"
AWGN_NO=-14
MPP_NO=-18
FADING_DIR="$SCRIPTPATH/fading"
if [ "$RADE_TEST_MODE" = RADEV1 ]; then
    # Retain the stable V1 corpus, over count and channel levels separately.
    speech="$PWD/rade_src/wav/mooneer.wav"
    TX_ARGS="-txtime 1 -txattempts 2"
    AWGN_NO=-18
    MPP_NO=-25
    if [ "$RADE_CHANNEL" = mpp ]; then
        TX_ARGS="-txtime 1 -txattempts 7"
        FADING_DIR="$PWD/reporting-fading"
        mkdir -p "$FADING_DIR" || fail "Cannot prepare fading fixture"
        fading="$SCRIPTPATH/fading/fast_fading_samples.float"
        [ -s "$fading" ] || fail "Missing required fading fixture"
        { head -c 16 "$fading"; for i in 1 2 3; do tail -c +17 "$fading"; done; } > "$FADING_DIR/fast_fading_samples.float" || fail "Cannot extend fading fixture"
    fi
fi
[ -s "$speech" ] || fail "Missing required speech recording"
rm -f testwithnoise.wav

# Start FreeDV in test mode to record TX
# Tee via process substitution (not a plain pipe) so the FreeDV log shows up in
# CI output while $! stays FreeDV's PID -> FREEDV_EXIT_CODE below is FreeDV's, not tee's.
"$FREEDV_BINARY" ${FREEDV_EXTRA_ARG:+"$FREEDV_EXTRA_ARG"} -f "$PWD/$FREEDV_CONF_FILE" -ut tx -utmode "$RADE_TEST_MODE" -txfile "$speech" $TX_ARGS > >(tee tmp.log) 2>&1 &

FDV_PID=$!

#if [ "$OPERATING_SYSTEM" != "Linux" ]; then
#    xctrace record --template "Audio System Trace" --window 2m --output "instruments_trace_${FDV_PID}.trace" --attach $FDV_PID
#fi

#sleep 30 
#screencapture ../screenshot.png
#wpctl status
#pw-top -b -n 5
wait $FDV_PID
FREEDV_EXIT_CODE=$?
FDV_PID=
#cat tmp.log

# Stop recording, play back in RX mode
kill "$RECORD_PID" 2>/dev/null || true
wait "$RECORD_PID" 2>/dev/null || true
RECORD_PID=

# Workaround/performance improvement: strip silence at beginning and end of recording
# As well as reducing the amount of audio that needs to be played back, it also helps
# ensure we don't accidentally run into a potential RADEV2 bug (https://github.com/freedv/rade_c/issues/8)
# Note: commands adapted from https://digitalcardboard.com/blog/2009/08/25/the-sox-of-silence/
[ -s test.wav ] || fail "Missing TX recording"
sox test.wav test_stripped.wav silence 1 0.1 1% reverse || fail "Cannot trim TX recording"
sox test_stripped.wav test.wav silence 1 0.1 1% reverse || fail "Cannot trim TX recording"

if [ $FREEDV_EXIT_CODE -eq 0 ]; then

    # The following reference measurements describe V2; V1 keeps its separate
    # levels/over counts above. Add noise to check reporting still decodes in a
    # degraded channel. ch fixes the noise density (--No), not the SNR: for
    # this recording (all.wav, -txtime 30 -txattempts 1, 11 overs) its SNR3k
    # is |No| - 11.3 dB, so --No -14 is ~2.7 dB and --No -18 ~6.7 dB; below
    # --No -22 that saturates, the added noise being under the recording's.
    #
    # Measured upstream on its reference build (Linux/PipeWire; these are not
    # W2MWS benchmark results). Overs carrying the callsign out
    # of 11, then tests passing -- one over reporting is enough):
    #   awgn  -14: 10/11, 10/10   -12: 9/11, 10/10   -10: 9/11, 5/5
    #         -8:   9/11,  5/5     -7: 2/11,  5/5     -6: 0/11,  0/5
    #   mpp   -18:  9/11, 10/10    -16: 9/11, 10/10   -14: 7/11, 5/5
    #         -12:  5/11,  5/5    -10: 1/11,  5/5     -9: 1/11, 5/5
    #         -8:   0/11,  0/5
    # The levels below have 7 dB (awgn) and 9 dB (mpp) of noise to spare
    # before the first one that fails every run. ch never seeds rand() and
    # this recording is repeatable, so a level gives the same count every
    # run and the end comes as a step, from a couple of overs to none: a
    # level that fails only sometimes is the sign no margin is left.
    CH_EXIT_CODE=0
    if [ "$1" == "mpp" ]; then
        sox $(pwd)/test.wav -t raw -r 8000 -c 1 -e signed-integer -b 16 - | "$CH_BINARY" - - --No "$MPP_NO" --mpp --fading_dir $FADING_DIR | sox -t raw -r 8000 -c 1 -e signed-integer -b 16 - -t wav $(pwd)/testwithnoise.wav
        CH_EXIT_CODE=$?
    elif [ "$1" == "awgn" ]; then
        sox $(pwd)/test.wav -t raw -r 8000 -c 1 -e signed-integer -b 16 - | "$CH_BINARY" - - --No "$AWGN_NO" | sox -t raw -r 8000 -c 1 -e signed-integer -b 16 - -t wav $(pwd)/testwithnoise.wav
        CH_EXIT_CODE=$?
    fi

    if [ $CH_EXIT_CODE -ne 0 ]; then
        # ch stopped part of the way through (e.g. running out of fading,
        # which lasts 60 s): what's left isn't the whole transmission, so
        # don't receive it.
        echo "FAIL: ch exited with $CH_EXIT_CODE, so not all of the recording went through the channel"
        FREEDV_EXIT_CODE=1
    elif [ "$RADE_CHANNEL" != clean ]; then
        mv "$(pwd)/testwithnoise.wav" "$(pwd)/test.wav" || fail "Missing channel recording"
    fi
fi

if [ $FREEDV_EXIT_CODE -eq 0 ]; then
    # Tee via process substitution: FreeDV log visible in CI, $! still FreeDV's PID.
    "$FREEDV_BINARY" ${FREEDV_EXTRA_ARG:+"$FREEDV_EXTRA_ARG"} -f "$PWD/$FREEDV_CONF_FILE" -ut rx -utmode "$RADE_TEST_MODE" -rxfile $(pwd)/test.wav > >(tee tmp.log) 2>&1 &
    FDV_PID=$!

    #if [ "$OPERATING_SYSTEM" != "Linux" ]; then
    #    xctrace record --template "Audio System Trace" --window 2m --output "instruments_trace_${FDV_PID}.trace" --attach $FDV_PID
    #fi
    wait $FDV_PID
    FREEDV_EXIT_CODE=$?
    #cat tmp.log
fi

if [ "$FREEDV_EXIT_CODE" -eq 0 ]; then
    grep -q 'Reporting callsign ZZ0ZZZ @ SNR' tmp.log || FREEDV_EXIT_CODE=1
fi
# The EXIT trap in virtual_audio_common.sh owns process/cable cleanup.
exit $FREEDV_EXIT_CODE
