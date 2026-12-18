# Unified W2MWS RADEV1/RADEV2 integration

The original experimental integration introduced `FreeDV 3.0.0-dev-W2MWS-radev2.1`.
These notes describe the implementation now consolidated into `w2mws` for the
unreleased W2MWS.26 preparation. Both waveforms use the stable product identity;
the dedicated experimental release stream is retired. The single release counter
is in the root `CMakeLists.txt`, with display identity derived in
`cmake/BuildIdentity.cmake`. This document is source guidance, not evidence of
completed build, runtime or interoperability validation.

Upstream PR #1664 replaced RADEV1 with RADEV2. W2MWS deliberately retains
both modes. They are not interoperable over the air: both stations must
choose the same mode, with no automatic on-air mode detection.

## References and dependency boundary

- Historical W2MWS Phase 1 baseline: `832af6e7`, originally using backend
  `9922bba3aed07c4b3d13ef7a4b003f917f253ded`.
- The current common backend is pinned at
  `b574f82b62d8e09a4213b9e83ee65ccc76b2b273` in
  `cmake/BuildFreeDVBackend.cmake`. Reporter refusal, sideband and QSY APIs
  are supplied natively and checked; obsolete backports are not applied.
- RADEV2 GUI reference: `drowe67/freedv-gui`, `ms-rade-v2`, inspected at
  `4a3d37ba95ebf3f18c375b4966ff78e269e3f0fb`.
- RADEV2 pipeline/text reference: `freedv/freedv-backend`, `radev2-dev`,
  `a1f2b4331c375cd73575616e78fa6993ffc16115`.
- The backend authoritatively pins `rade_c` at
  `28d4483acf7e4926a198b55d4efe1727d1b8dec5` (public API 2.5, both modes),
  and RNNoise at `fc853c0d8520e7d27d3c4347cd599eb4cc0f4387`.
  RADE selects Opus 1.6.1's release archive with SHA256
  `6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1`.
  The old GUI-side RADE rewriting script is retired. The historical Phase 1
  pin was `c8a3dc156045cae2cd251e1a4be0c304c9ddf2f9`.
- Both modes use public `rade_speech_enc`/`rade_speech_dec` handles owned by
  the interface. A speech frame is 160 samples at 16 kHz and 36 features;
  modem aggregate sizes come from public queries on the selected instance.
  RADEV2 does not include private Opus headers or inspect `struct rade`.

The new files in `src/pipeline/radev2` are adapted from the pipeline/text
reference above, retaining its license. Class, text API, and internal text
type names are distinct from the backend's RADEV1 names. `ldpc_code.h` is the
reference's per-instance LDPC implementation; it uses the unchanged parity
matrix exposed by the pinned backend. No RADEV2 backend-wide merge is needed.

## Selection and active session

`/Modem/SelectedRadeMode` remains 1 (RADEV1) or 2 (RADEV2). Missing/invalid
values still default to RADEV1. The Control panel remains shared between
Notebook and Independent workspaces. Changes save without starting the modem,
and persist across application sessions. Mode changes remain locked while
starting, running, and stopping. The modes retain independent FreeDV Reporter
hostname settings, both defaulting to `qso.freedv.org`. Loading a saved RADEV2
hostname equal to the former default, `reporter-radev2.k6aq.net`, migrates and
persists it; other custom values (including blank) and the RADEV1 setting remain unchanged.
Mode changes replace the Reporter session even for equal endpoints; reporting
uses the active session's mode identity.

`FreeDVInterface::start()` accepts a typed mode and reports success. It opens
one RADE instance, using `RADE_MODE_V2` only for RADEV2. The pinned RADE API
uses built-in V1/V2 weights and ignores the model filename. It initializes
only the chosen mode's encoder, decoder, and (for V2) synchronization model;
selected-mode feature extraction and FARGAN speech synthesis are also
initialized for that session. Both modes' read-only weight tables are present
in the library; there are no external RADEV2 model files to install.

The active mode is published only after successful initialization. UI status
and Reporter obtain the protocol name from that session, not the persisted
selection. Initialization failure stops startup with a message and releases
partially allocated resources; there is no fallback to another codec. Normal
shutdown retains the existing ordering: stop/join processing and destroy the
pipelines before closing their borrowed codec/text resources. Cleanup is
safe to repeat after an unsuccessful start.

## Transmit, receive, and text

RADEV1 continues to use the pinned backend's `RADETransmitStep`,
`RADEReceiveStep`, and `rade_text` implementation. Its scaling, frame queries,
eight-character callsign handling, EOO data buffer, and EOO QPSK/LDPC text
framing are preserved.

RADEV2 uses the separately named `RADEV2TransmitStep` and `RADEV2ReceiveStep`.
They size feature/modem/EOO buffers from the opened instance's API queries.
The receive output bound reserves space for every speech frame a single
decode can emit. TX/RX sample conversion follows the RADEV2 reference's
`RADE_INT16_SCALE` convention. The real-time steps retain preallocated buffers.

RADEV2 text repeats LDPC(112,56) BPSK codewords at one data symbol per modem
frame (about 25 bit/s). TX calls `rade_tx_set_data_symbol()` before modulation;
RX feeds `rade_rx_get_data_symbol()` into its independent decoder. It supports
up to four eight-character blocks, with CRC and block reassembly, and resets
RX combination/reassembly state on loss of sync or pipeline reset. A short
over may finish before a callsign codeword can be decoded.

RADEV2 still emits EOO for modem shutdown, but carries no text in that frame.
Only the V2 receive step passes a null EOO data buffer to `rade_rx()`. RADEV1
always keeps the backend's allocated EOO buffer, including when reporting is
disabled. The existing W2MWS short-PTT/VOX drain logic, resampling, audio
routing and Reporter endpoints are unchanged.

## Operator guidance and transcription discontinuation

Mistuning indicators apply only to RADEV2. Spectrum and waterfall tuning
controls remain available in both modes and both Independent and Notebook
workspaces: double-click to adjust tuning and middle-click to re-center it.
The [user manual](../USER_MANUAL.md#freedv-modes) retains the existing RADEV1
figures and upstream RADEV2 figures (-5 dB minimum SNR and low latency). These
mode characteristics are separate from application CPU-utilization benchmarks.

Decoded Speech transcription is permanently discontinued. Historical,
configuration-specific controlled Windows
RADEV1 voice-decoding benchmarks showed approximately 96% lower application
CPU utilization after its removal, including overhead previously incurred
with the transcription window closed. Legacy stable .21 and experimental .11
remain available on GitHub, but transcription will receive no further
development, maintenance or support. Normal digital voice decoding and native
RADE text/callsign functionality are unaffected. See the
[README notice](../README.md#discontinuation-of-decoded-speech-speech-to-text).

## Local validation to perform

Reconfigure CMake before compiling: new pipeline sources and updated
dependency selections must be generated. Prefer a fresh unified W2MWS build
directory. Existing fetched-source overrides or disconnected dependency
builds must also use the pinned codec revision; do not reuse an older
`librade.dll` beside the new executable. The LLVM-MinGW toolchain is
preserved; the updated Opus archive is selected
through the fixed backend/RADE revisions, and both modes use the existing
pipeline library.

No build, tests, or CMake reconfiguration were run for this documentation phase.
For production artifacts follow [Unified release preparation](RELEASING.md),
including the fixed candidate and complete dual-mode verification requirements.
After compiling locally:

1. Run `ConfigMigrationTest`, `FreeDVInterfaceTest`, `RadeV2TextTest`, and the
   existing `TxRxThreadTest` plus backend RADEV1 loopback/text regression tests.
   The new interface cases check V2 frame sizes, V2-to-V1 restart, V2 voice
   with reporting disabled, and streamed callsign reception before EOO.
2. Run GUI scenarios `rade_mode_selection`, `rade_mode_startup`, and
   `rade_mode_while_running` in `test/gui/test_main_window.py`. The latter
   scenarios require the existing virtual-audio test setup. They cover both
   workspaces, manual/automatic startup, session switching, labels, and locking.
3. Against an independent RADEV1 peer, compare speech, synchronization, SNR,
   EOO callsign reports, Reporter/watchlist updates, and WSJT-X logging with
   published stable W2MWS.25. Verify callsigns still arrive at end of over.
4. Against the pinned RADEV2 reference peer, test voice in both directions,
   short and compound callsigns during a sufficiently long over (20-40 s),
   reporting disabled, EOO, loss/reacquisition of sync, and repeated PTT.
   Verify Reporter and status identify the actual codec as RADEV2.
5. In both modes check very short PTT, normal PTT, VOX drain, Tune, voice
   keyer, analog passthrough, 44.1/48 kHz routing, full duplex, and stop/close
   during TX. Confirm PTT releases and no EOO samples or audio are stranded.
6. Switch V1/V2 between sessions repeatedly in Notebook and Independent
   workspaces. Check snapping, saved geometry/appearance, auxiliary windows,
   and stable W2MWS title/About version identity, independent of waveform.

Compatibility and performance remain subject to these local checks. Startup
uses a separate throwaway warmup instance for the selected mode, with RAII
cleanup, to page in weights without altering the live modem state. Check
cold-start TX/RX latency and audio underruns under load as well as steady-state
operation. There is no automatic on-air mode detection: both stations must
choose the same mode. The RADEV2 text format tracks the pinned reference,
not an assumption that future `radev2-dev` revisions will remain compatible.
